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
