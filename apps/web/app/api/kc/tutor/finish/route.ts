import { generateText, jsonSchema, Output } from "ai";

import { api, ApiError } from "@/lib/api";
import { judgeModelForCall } from "@/lib/graph2";
import type { KcTutorSession } from "@/lib/kc";
import { languageModel } from "@/lib/language-model";
import { kcModel, missingKeyMessage } from "@/lib/kc-models";
import { readModelUsage } from "@/lib/model-usage";

export const runtime = "nodejs";
export const maxDuration = 60;

function schedule(task: () => Promise<void>): void {
  void import("next/server")
    .then((mod) => {
      if (typeof mod.after === "function") {
        mod.after(task);
        return;
      }
      void task();
    })
    .catch(() => {
      void task();
    });
}

async function runJudge(sessionId: string, tutorModel: string): Promise<void> {
  try {
    const promptBundle = await api<{
      skipped?: boolean;
      system_prompt?: string;
      user_prompt?: string;
      response_schema?: Record<string, unknown>;
      temperature?: number;
    }>(`/kc/tutor/sessions/${encodeURIComponent(sessionId)}/graph2/judge-prompt`, { method: "POST" });
    if (promptBundle.skipped || !promptBundle.system_prompt || !promptBundle.user_prompt || !promptBundle.response_schema) {
      return;
    }
    const judgeModel = judgeModelForCall(tutorModel, process.env.GRAPH2_JUDGE_MODEL);
    if (missingKeyMessage(judgeModel)) {
      await api(`/kc/tutor/sessions/${encodeURIComponent(sessionId)}/graph2/judge-failed`, { method: "POST" }).catch(() => undefined);
      return;
    }
    const result = await generateText({
      model: languageModel(judgeModel),
      instructions: promptBundle.system_prompt,
      prompt: promptBundle.user_prompt,
      temperature: typeof promptBundle.temperature === "number" ? promptBundle.temperature : 0,
      output: Output.object({ schema: jsonSchema(promptBundle.response_schema) }),
    });
    const parsed = result.output && typeof result.output === "object" ? result.output : result.text ? JSON.parse(result.text) : null;
    if (!parsed || typeof parsed !== "object") throw new Error("Batch judge returned an unreadable payload.");
    await api(`/kc/tutor/sessions/${encodeURIComponent(sessionId)}/graph2/judge-result`, {
      method: "POST",
      body: JSON.stringify(parsed),
    });
    const usage = readModelUsage(result.usage);
    await api(`/kc/sessions/${encodeURIComponent(sessionId)}/token-usage`, {
      method: "POST",
      body: JSON.stringify({ kind: "judge", model: judgeModel, message_id: null, ...usage }),
    }).catch(() => undefined);
  } catch {
    await api(`/kc/tutor/sessions/${encodeURIComponent(sessionId)}/graph2/judge-failed`, { method: "POST" }).catch(() => undefined);
  }
}

export async function POST(req: Request) {
  let body: { sessionId?: string; revision?: number };
  try {
    body = (await req.json()) as { sessionId?: string; revision?: number };
  } catch {
    return new Response("Expected JSON with sessionId and revision.", { status: 400 });
  }
  if (!body.sessionId) return new Response("sessionId is required.", { status: 400 });
  try {
    const session = await api<KcTutorSession & { course_complete?: boolean; graph2_judge_pending?: boolean }>(
      `/kc/tutor/sessions/${encodeURIComponent(body.sessionId)}/items/finish`,
      {
        method: "POST",
        body: JSON.stringify({ revision: typeof body.revision === "number" ? body.revision : 0 }),
      },
    );
    if (session.graph2_judge_pending) {
      schedule(async () => {
        await runJudge(body.sessionId || "", kcModel(session.tutor_model));
      });
    }
    if (session.course_complete) {
      schedule(async () => {
        await fetch(new URL("/api/kc/tutor/course-summary", req.url), {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ sessionId: body.sessionId, model: session.tutor_model }),
        }).catch(() => undefined);
      });
    }
    return Response.json(session);
  } catch (error) {
    const message = error instanceof Error ? error.message : "The topic could not be finished.";
    const status = error instanceof ApiError ? error.status : 502;
    return new Response(message, { status });
  }
}
