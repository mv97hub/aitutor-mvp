import { generateText, jsonSchema, Output } from "ai";

import { api } from "@/lib/api";
import { languageModel } from "@/lib/language-model";
import { kcModel, missingKeyMessage } from "@/lib/kc-models";

export const runtime = "nodejs";
export const maxDuration = 60;

export async function POST(req: Request) {
  let body: { sessionId?: string; model?: string };
  try {
    body = (await req.json()) as { sessionId?: string; model?: string };
  } catch {
    return new Response("Expected JSON with sessionId.", { status: 400 });
  }
  if (!body.sessionId) return new Response("sessionId is required.", { status: 400 });
  const modelName = kcModel(body.model);
  if (missingKeyMessage(modelName)) return Response.json({ skipped: true });
  const prompt = await api<{
    system_prompt: string;
    user_prompt: string;
    response_schema: Record<string, unknown>;
    temperature: number;
  }>(`/kc/tutor/sessions/${encodeURIComponent(body.sessionId)}/course-summary-prompt`, { method: "POST" });
  const result = await generateText({
    model: languageModel(modelName),
    instructions: prompt.system_prompt,
    prompt: prompt.user_prompt,
    temperature: prompt.temperature,
    output: Output.object({ schema: jsonSchema(prompt.response_schema) }),
  });
  const parsed = (result.output ?? {}) as { child?: string; parent?: string };
  const stored = await api(`/kc/tutor/sessions/${encodeURIComponent(body.sessionId)}/course-summary`, {
    method: "POST",
    body: JSON.stringify({ child: parsed.child || "", parent: parsed.parent || "" }),
  });
  return Response.json(stored);
}
