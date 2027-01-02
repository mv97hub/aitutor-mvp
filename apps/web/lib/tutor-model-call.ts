import { generateText, jsonSchema, Output, streamText, wrapLanguageModel, type LanguageModelMiddleware } from "ai";

import { languageModel } from "@/lib/language-model";
import { GPT6_LUNA_MODEL, modelForCall } from "@/lib/kc-models";
import { modelCallSignal } from "@/lib/model-timeout";
import { readModelUsage, type ModelUsageCounts } from "@/lib/model-usage";
import { replyReadyToShow } from "@/lib/tutor-reply-stream";

export type LessonMessage = { role: "user" | "assistant"; content: string };

export type StoredCall = {
  system_prompt: string;
  messages: unknown;
  model: string;
};

export type TutorObjectResult = {
  output: unknown;
  text: string;
  usage: ModelUsageCounts;
  captured: StoredCall | null;
};

const TURN_MARK = "\n\nThis turn\n";

/** Keep the stable teaching prefix in instructions so later turns can reuse it. */
export function tutorCallPrompt(systemPrompt: string, prompt: string) {
  const at = systemPrompt.indexOf(TURN_MARK);
  if (at < 0) return { instructions: systemPrompt, prompt };
  return {
    instructions: systemPrompt.slice(0, at),
    prompt: `${systemPrompt.slice(at + 2)}\n\n${prompt}`,
  };
}

export function lessonMessagesOf(value: unknown): LessonMessage[] {
  if (!Array.isArray(value)) return [];
  const rows: LessonMessage[] = [];
  for (const item of value) {
    if (!item || typeof item !== "object") continue;
    const role = (item as { role?: unknown }).role;
    const content = (item as { content?: unknown }).content;
    if ((role === "user" || role === "assistant") && typeof content === "string" && content.trim()) {
      rows.push({ role, content });
    }
  }
  return rows;
}

/** GPT-6 Luna lesson turns use low reasoning effort. Other models keep temperature. */
export function tutorLessonCallSettings(modelName: string, temperature: number) {
  if (modelForCall(modelName) === GPT6_LUNA_MODEL) {
    return { reasoning: "low" as const };
  }
  return { temperature };
}

/** Prior lesson lines, then this turn's prompt and latest child line. */
export function tutorCallMessages(systemPrompt: string, prompt: string, lessonMessages: unknown) {
  const call = tutorCallPrompt(systemPrompt, prompt);
  const prior = lessonMessagesOf(lessonMessages);
  return {
    instructions: call.instructions,
    prompt: call.prompt,
    messages: [...prior, { role: "user" as const, content: call.prompt }],
  };
}

function captureMiddleware(
  systemPrompt: string,
  messages: unknown,
  modelName: string,
  setCaptured: (value: StoredCall) => void,
): LanguageModelMiddleware {
  const capture = (_params: unknown, modelId: string) => {
    setCaptured({
      system_prompt: systemPrompt,
      messages,
      model: modelId || modelName,
    });
  };
  return {
    specificationVersion: "v4",
    wrapGenerate: async ({ doGenerate, params, model }) => {
      capture(params, model.modelId || modelName);
      return doGenerate();
    },
    wrapStream: async ({ doStream, params, model }) => {
      capture(params, model.modelId || modelName);
      return doStream();
    },
  };
}

/** Stream a structured tutor object. onReply fires once the reply is safe to show. */
export async function streamTutorObject(input: {
  modelName: string;
  systemPrompt: string;
  prompt: string;
  temperature: number;
  schema: Record<string, unknown>;
  lessonMessages?: unknown;
  onReply?: (text: string) => void;
}): Promise<TutorObjectResult> {
  let captured: StoredCall | null = null;
  let shown = "";
  const call = tutorCallMessages(input.systemPrompt, input.prompt, input.lessonMessages);
  const result = streamText({
    model: wrapLanguageModel({
      model: languageModel(input.modelName),
      middleware: captureMiddleware(input.systemPrompt, call.messages, input.modelName, (value) => {
        captured = value;
      }),
    }),
    instructions: call.instructions,
    messages: call.messages,
    ...tutorLessonCallSettings(input.modelName, input.temperature),
    output: Output.object({ schema: jsonSchema(input.schema) }),
    abortSignal: modelCallSignal(),
  });
  for await (const partial of result.partialOutputStream) {
    const ready = replyReadyToShow(partial);
    if (ready.ready && ready.text && ready.text !== shown) {
      shown = ready.text;
      input.onReply?.(ready.text);
    }
  }
  const output = await result.output;
  const text = (await result.text) || "";
  const usage = readModelUsage(await result.usage);
  if (!shown && output && typeof output === "object" && !Array.isArray(output)) {
    const reply = typeof (output as { reply?: unknown }).reply === "string" ? (output as { reply: string }).reply : "";
    const ready = replyReadyToShow({ ...(output as Record<string, unknown>), seen: (output as { seen?: unknown }).seen ?? {} });
    if (ready.text) input.onReply?.(ready.text);
  }
  return { output, text, usage, captured };
}

export async function generateTutorObject(input: {
  modelName: string;
  systemPrompt: string;
  prompt: string;
  temperature: number;
  schema: Record<string, unknown>;
  lessonMessages?: unknown;
}): Promise<TutorObjectResult> {
  let captured: StoredCall | null = null;
  const call = tutorCallMessages(input.systemPrompt, input.prompt, input.lessonMessages);
  const result = await generateText({
    model: wrapLanguageModel({
      model: languageModel(input.modelName),
      middleware: captureMiddleware(input.systemPrompt, call.messages, input.modelName, (value) => {
        captured = value;
      }),
    }),
    instructions: call.instructions,
    messages: call.messages,
    ...tutorLessonCallSettings(input.modelName, input.temperature),
    output: Output.object({ schema: jsonSchema(input.schema) }),
    abortSignal: modelCallSignal(),
  });
  return {
    output: result.output,
    text: result.text || "",
    usage: readModelUsage(result.usage),
    captured,
  };
}
