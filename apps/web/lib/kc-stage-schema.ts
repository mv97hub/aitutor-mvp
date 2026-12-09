/**
 * Bounds that strict response schemas have rejected before any token.
 * The stage checkers still enforce the same limits.
 */
const STRICT_BOUNDS = new Set([
  "minItems",
  "maxItems",
  "minimum",
  "maximum",
  "exclusiveMinimum",
  "exclusiveMaximum",
  "minLength",
  "maxLength",
]);

const EMPTY_OUTPUT = "No output generated. Check the stream for errors.";

/** What a parent sees when the model text is not an object. The SDK wording stays off the page. */
export const UNREADABLE_OBJECT_REPLY = "The model reply could not be read.";

type JsonResponseFormat = {
  type?: string;
  schema?: unknown;
  name?: string;
  description?: string;
};

type ModelPromptMessage = {
  role: string;
  content: unknown;
};

/**
 * DeepSeek Flash is called on an OpenAI-compatible chat route. That route sends
 * strict json_schema, which DeepSeek does not return as bare JSON: the text is
 * prose or a fenced block, and the SDK reports that it could not parse it.
 * json_object is the format DeepSeek documents. The schema moves into the prompt.
 */
export function openRouterJsonParams<T extends { responseFormat?: JsonResponseFormat; prompt?: ModelPromptMessage[] }>(
  params: T,
): T {
  const format = params.responseFormat;
  if (!format || format.type !== "json" || format.schema == null) return params;
  const reminder = `Return one JSON object and no other text. The object matches this JSON schema: ${JSON.stringify(format.schema)}`;
  const responseFormat: JsonResponseFormat = { type: "json" };
  if (format.name != null) responseFormat.name = format.name;
  if (format.description != null) responseFormat.description = format.description;
  return {
    ...params,
    responseFormat,
    prompt: appendJsonReminder(params.prompt ?? [], reminder),
  } as T;
}

function appendJsonReminder(prompt: ModelPromptMessage[], reminder: string): ModelPromptMessage[] {
  const next = prompt.map((message) => ({ ...message }));
  const system = next.find((message) => message.role === "system");
  if (system && typeof system.content === "string") {
    system.content = `${system.content}\n${reminder}`;
    return next;
  }
  if (system && Array.isArray(system.content)) {
    system.content = [...system.content, { type: "text", text: reminder }];
    return next;
  }
  return [{ role: "system", content: reminder }, ...next];
}

function replyText(error: unknown): string {
  if (!error || typeof error !== "object" || !("text" in error)) return "";
  const text = (error as { text?: unknown }).text;
  return typeof text === "string" ? text : "";
}

/** True when the SDK received text and could not read it as JSON. A schema miss is a different error. */
export function isUnparsedObjectError(error: unknown): boolean {
  const message = error instanceof Error ? error.message : typeof error === "string" ? error : "";
  return message.toLowerCase().includes("could not parse the response");
}

function parseObject(slice: string): Record<string, unknown> | undefined {
  const candidates = [slice, slice.replace(/,\s*([}\]])/g, "$1")];
  for (const candidate of candidates) {
    try {
      const value = JSON.parse(candidate) as unknown;
      if (value && typeof value === "object" && !Array.isArray(value)) return value as Record<string, unknown>;
    } catch {
      /* The next candidate drops a trailing comma. */
    }
  }
  return undefined;
}

function objectSlice(text: string): Record<string, unknown> | undefined {
  const start = text.indexOf("{");
  if (start < 0) return undefined;
  let depth = 0;
  let inString = false;
  let escape = false;
  for (let index = start; index < text.length; index += 1) {
    const char = text[index];
    if (inString) {
      if (escape) escape = false;
      else if (char === "\\") escape = true;
      else if (char === '"') inString = false;
      continue;
    }
    if (char === '"') inString = true;
    else if (char === "{") depth += 1;
    else if (char === "}") {
      depth -= 1;
      if (depth === 0) return parseObject(text.slice(start, index + 1));
    }
  }
  return undefined;
}

/** A JSON object from bare text, a markdown fence, or a think block. Prose stays unread. */
export function objectFromModelText(text: string): Record<string, unknown> | undefined {
  const withoutThink = text.replace(/<think>[\s\S]*?<\/think>/gi, " ");
  const chunks = [withoutThink];
  for (const match of withoutThink.matchAll(/```(?:json)?\s*([\s\S]*?)```/gi)) {
    if (match[1]) chunks.unshift(match[1]);
  }
  for (const chunk of chunks) {
    const found = objectSlice(chunk);
    if (found) return found;
  }
  return undefined;
}

/**
 * A parsed object when the SDK could not read one, or the original error.
 * A reply that is still not JSON becomes one plain sentence.
 */
export function stageObjectResult(error: unknown): { ok: true; value: Record<string, unknown> } | { ok: false; error: Error } {
  if (!isUnparsedObjectError(error)) {
    return { ok: false, error: error instanceof Error ? error : new Error(UNREADABLE_OBJECT_REPLY) };
  }
  const recovered = objectFromModelText(replyText(error));
  if (recovered) return { ok: true, value: recovered };
  return { ok: false, error: new Error(UNREADABLE_OBJECT_REPLY) };
}

function isSchemaNode(value: Record<string, unknown>): boolean {
  return (
    "type" in value ||
    "properties" in value ||
    "items" in value ||
    "anyOf" in value ||
    "oneOf" in value ||
    "allOf" in value ||
    "enum" in value
  );
}

/** Drop strict-mode bounds. A property whose name is one of those words stays. */
export function modelSchema(schema: unknown): unknown {
  if (Array.isArray(schema)) return schema.map((item) => modelSchema(item));
  if (!schema || typeof schema !== "object") return schema;
  const record = schema as Record<string, unknown>;
  const schemaNode = isSchemaNode(record);
  const out: Record<string, unknown> = {};
  for (const [key, value] of Object.entries(record)) {
    if (schemaNode && STRICT_BOUNDS.has(key)) continue;
    if (key === "properties" && value && typeof value === "object" && !Array.isArray(value)) {
      const properties: Record<string, unknown> = {};
      for (const [name, child] of Object.entries(value as Record<string, unknown>)) {
        properties[name] = modelSchema(child);
      }
      out.properties = properties;
      continue;
    }
    out[key] = modelSchema(value);
  }
  return out;
}

/** The provider error, when the stream recorded nothing and hid that error. */
export function stageStreamFailure(failure: unknown, streamError: unknown): Error {
  const message = failure instanceof Error ? failure.message : "";
  const empty = message === EMPTY_OUTPUT || message.startsWith("No output generated.");
  if (empty && streamError instanceof Error && streamError.message.trim() && streamError.message !== message) {
    return streamError;
  }
  if (failure instanceof Error) return failure;
  return new Error("The model reply could not be read.");
}
