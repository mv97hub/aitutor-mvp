import { generateText, jsonSchema, Output, wrapLanguageModel, type LanguageModelMiddleware } from "ai";

import { api, ApiError } from "@/lib/api";
import { judgeModelForCall } from "@/lib/graph2";
import type { KcTutorSession } from "@/lib/kc";
import { languageModel } from "@/lib/language-model";
import { modelCallSignal } from "@/lib/model-timeout";
import { isKcModel, kcModel, missingKeyMessage, modelForCall } from "@/lib/kc-models";
import { readModelUsage, type ModelUsageCounts } from "@/lib/model-usage";
import { requestForCall, type ModelCall } from "@/lib/stored-prompt";
import { finishSavedTurn, newTutorMessageId } from "@/lib/tutor-turn";

export const runtime = "nodejs";
export const maxDuration = 60;

type TurnBundle = KcTutorSession & {
  replayed?: boolean;
  system_prompt: string;
  response_schema: Record<string, unknown>;
  temperature: number;
  user_message?: string;
};

type Decision = {
  reply: string;
  decision: string;
  substep_passed: boolean;
  block_complete: boolean;
  generated_mcq: Record<string, unknown> | null;
  rubric_met: string[];
  misconception: string | null;
  hint_tier: string;
  help_requested: boolean;
  off_course: boolean;
  ready_to_move_on: boolean;
  affect: string;
  confidence: string;
  score_justification: string;
  what_was_strong: string;
  what_to_work_on: string;
  safety_flag: string;
};

type StoredCall = {
  system_prompt: string;
  messages: unknown;
  model: string;
};

async function releaseClaim(sessionId: string, turnId: string): Promise<void> {
  if (!turnId) return;
  await api(`/kc/tutor/sessions/${encodeURIComponent(sessionId)}/turn/release`, {
    method: "POST",
    body: JSON.stringify({ turn_id: turnId }),
  }).catch(() => undefined);
}

function replyUnreadable(reply: string, errorMessage = ""): boolean {
  const text = reply.trim();
  if (!errorMessage) return !text || /^[.…·\s]+$/.test(text);
  const low = errorMessage.toLowerCase();
  return (
    low.includes("no object generated") ||
    low.includes("could not parse") ||
    low.includes("did not write a reply")
  );
}

function blankDecision(): Decision & { reply_unreadable: true } {
  return {
    reply: "",
    decision: "stay",
    substep_passed: false,
    block_complete: false,
    generated_mcq: null,
    rubric_met: [],
    misconception: null,
    hint_tier: "nudge",
    help_requested: false,
    off_course: false,
    ready_to_move_on: false,
    affect: "engaged",
    confidence: "ok",
    score_justification: "",
    what_was_strong: "",
    what_to_work_on: "",
    safety_flag: "none",
    reply_unreadable: true,
  };
}

function asDecision(value: unknown): Decision | null {
  if (!value || typeof value !== "object") return null;
  const row = value as Partial<Decision>;
  if (typeof row.reply !== "string" || typeof row.decision !== "string") return null;
  const generated = row.generated_mcq;
  return {
    reply: row.reply,
    decision: row.decision,
    substep_passed: Boolean(row.substep_passed),
    block_complete: Boolean(row.block_complete),
    generated_mcq:
      generated && typeof generated === "object" && !Array.isArray(generated)
        ? (generated as Record<string, unknown>)
        : null,
    rubric_met: Array.isArray(row.rubric_met) ? row.rubric_met.map(String) : [],
    misconception: typeof row.misconception === "string" ? row.misconception : null,
    hint_tier: typeof row.hint_tier === "string" ? row.hint_tier : "nudge",
    help_requested: Boolean(row.help_requested),
    off_course: Boolean(row.off_course),
    ready_to_move_on: row.ready_to_move_on === true,
    affect: typeof row.affect === "string" ? row.affect : "engaged",
    confidence: typeof row.confidence === "string" ? row.confidence : "ok",
    score_justification: typeof row.score_justification === "string" ? row.score_justification : "",
    what_was_strong: typeof row.what_was_strong === "string" ? row.what_was_strong : "",
    what_to_work_on: typeof row.what_to_work_on === "string" ? row.what_to_work_on : "",
    safety_flag: typeof row.safety_flag === "string" && row.safety_flag ? row.safety_flag : "none",
  };
}

type JudgePromptBundle = {
  skipped?: boolean;
  system_prompt?: string;
  user_prompt?: string;
  response_schema?: Record<string, unknown>;
  eligible_skills?: string[];
  temperature?: number;
};

async function runPostCloseJudge(sessionId: string, tutorModel: string): Promise<void> {
  try {
    const promptBundle = await api<JudgePromptBundle>(
      `/kc/tutor/sessions/${encodeURIComponent(sessionId)}/graph2/judge-prompt`,
      { method: "POST" },
    );
    if (
      promptBundle.skipped ||
      !promptBundle.system_prompt ||
      !promptBundle.user_prompt ||
      !promptBundle.response_schema
    ) {
      return;
    }
    const judgeModel = judgeModelForCall(tutorModel, process.env.GRAPH2_JUDGE_MODEL);
    if (missingKeyMessage(judgeModel)) {
      await api(`/kc/tutor/sessions/${encodeURIComponent(sessionId)}/graph2/judge-failed`, { method: "POST" }).catch(
        () => undefined,
      );
      return;
    }
    const result = await generateText({
      model: languageModel(judgeModel),
      instructions: promptBundle.system_prompt,
      prompt: promptBundle.user_prompt,
      temperature: typeof promptBundle.temperature === "number" ? promptBundle.temperature : 0,
      output: Output.object({ schema: jsonSchema(promptBundle.response_schema) }),
      abortSignal: modelCallSignal(),
    });
    const parsed =
      result.output && typeof result.output === "object"
        ? result.output
        : result.text
          ? JSON.parse(result.text)
          : null;
    if (!parsed || typeof parsed !== "object") {
      throw new Error("Batch judge returned an unreadable payload.");
    }
    await api(`/kc/tutor/sessions/${encodeURIComponent(sessionId)}/graph2/judge-result`, {
      method: "POST",
      body: JSON.stringify(parsed),
    });
    const judgeUsage = readModelUsage(result.usage);
    await api(`/kc/sessions/${encodeURIComponent(sessionId)}/token-usage`, {
      method: "POST",
      body: JSON.stringify({
        kind: "judge",
        model: judgeModel,
        message_id: null,
        ...judgeUsage,
      }),
    }).catch(() => undefined);
  } catch {
    // Sync biomarkers, end card, and previous tutor note remain intact on judge failure.
    await api(`/kc/tutor/sessions/${encodeURIComponent(sessionId)}/graph2/judge-failed`, { method: "POST" }).catch(
      () => undefined,
    );
  }
}

function schedulePostCloseTask(task: () => Promise<void>): void {
  // Use Next.js `after()` in server requests so the batch judge runs post-response
  // without blocking the closing reply, while staying loadable under Node ESM tests.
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

export async function POST(req: Request) {
  let body: {
    sessionId?: string;
    answer?: string;
    model?: string;
    turnId?: string;
    revision?: number;
    intent?: string;
    itemId?: string;
    depth?: string;
    checkId?: string;
    choiceIndex?: number;
    sureness?: string;
  };
  try {
    body = (await req.json()) as typeof body;
  } catch {
    return new Response("Expected JSON with sessionId and answer.", { status: 400 });
  }
  const sessionId = body.sessionId;
  const answer = typeof body.answer === "string" ? body.answer.trim() : "";
  const turnId = typeof body.turnId === "string" ? body.turnId.trim() : "";
  const revision = typeof body.revision === "number" ? body.revision : 0;
  if (!sessionId) return new Response("sessionId is required.", { status: 400 });
  if (!answer) return new Response("Write an answer first.", { status: 400 });

  const requested = typeof body.model === "string" ? body.model.trim() : "";
  const called = requested ? modelForCall(requested) : "";
  if (requested && !isKcModel(called)) {
    return new Response("That model is not allowed.", { status: 422 });
  }

  let prior: KcTutorSession;
  try {
    prior = await api<KcTutorSession>(`/kc/tutor/sessions/${sessionId}`);
  } catch (error) {
    const message = error instanceof Error ? error.message : "Could not load the session.";
    return new Response(message, { status: 502 });
  }
  const modelName = called && isKcModel(called) ? called : kcModel(prior.tutor_model);
  const missingKey = missingKeyMessage(modelName);
  // A legacy unkeyed claim immediately writes the learner message.
  if (!turnId && missingKey) return new Response(missingKey, { status: 503 });

  let bundle: TurnBundle;
  try {
    bundle = await api<TurnBundle>(`/kc/tutor/sessions/${sessionId}/turn`, {
      method: "POST",
      body: JSON.stringify({
        answer,
        ...(turnId ? { turn_id: turnId, revision } : {}),
        ...(typeof body.intent === "string" ? { intent: body.intent } : {}),
        ...(typeof body.itemId === "string" ? { item_id: body.itemId } : {}),
        ...(typeof body.depth === "string" ? { depth: body.depth } : {}),
        ...(typeof body.checkId === "string" ? { check_id: body.checkId } : {}),
        ...(typeof body.choiceIndex === "number" ? { choice_index: body.choiceIndex } : {}),
        ...(typeof body.sureness === "string" ? { sureness: body.sureness } : {}),
      }),
    });
  } catch (error) {
    const message = error instanceof Error ? error.message : "Could not store the answer.";
    return new Response(message, { status: error instanceof ApiError && error.status === 409 ? 409 : 502 });
  }
  if (bundle.replayed) return Response.json(bundle);
  if (missingKey) {
    await releaseClaim(sessionId, turnId);
    return new Response(missingKey, { status: 503 });
  }

  let captured: StoredCall | null = null;
  const captureRequest: LanguageModelMiddleware = {
    specificationVersion: "v4",
    wrapGenerate: async ({ doGenerate, params, model }) => {
      const request = requestForCall(params as ModelCall, bundle.system_prompt);
      captured = {
        system_prompt: request.system_prompt,
        messages: Array.isArray(request.messages) ? request.messages : [],
        model: model.modelId || modelName,
      };
      return doGenerate();
    },
  };

  const graded = typeof bundle.user_message === "string" ? bundle.user_message.trim() : "";
  const childLine = graded || answer;
  let decision: Decision | null = null;
  let itemDecision: Record<string, unknown> | null = null;
  let goalsUnreadable = false;
  let usage: ModelUsageCounts = readModelUsage(undefined);
  const goalsTurn = bundle.recipe === "item_walk";
  const started = Date.now();
  try {
    const result = await generateText({
      model: wrapLanguageModel({ model: languageModel(modelName), middleware: captureRequest }),
      instructions: bundle.system_prompt,
      prompt: childLine,
      temperature: bundle.temperature,
      output: Output.object({ schema: jsonSchema(bundle.response_schema) }),
      abortSignal: modelCallSignal(),
    });
    usage = readModelUsage(result.usage);
    if (goalsTurn) {
      const raw = result.output && typeof result.output === "object" ? result.output : result.text ? JSON.parse(result.text) : null;
      itemDecision = raw && typeof raw === "object" && !Array.isArray(raw) ? (raw as Record<string, unknown>) : null;
      const reply = typeof itemDecision?.reply === "string" ? itemDecision.reply : "";
      goalsUnreadable = replyUnreadable(reply);
      decision = {
        ...blankDecision(),
        reply,
        safety_flag: typeof itemDecision?.safety_flag === "string" ? itemDecision.safety_flag : "none",
      };
    } else {
      decision = asDecision(result.output);
      if (!decision && result.text) {
        try {
          decision = asDecision(JSON.parse(result.text));
        } catch {
          decision = null;
        }
      }
    }
  } catch (error) {
    const message = error instanceof Error ? error.message : "The tutor could not answer.";
    if (!replyUnreadable("", message)) {
      await releaseClaim(sessionId, turnId);
      return new Response(message, { status: 502 });
    }
    decision = blankDecision();
  }
  if (goalsTurn) {
    console.info(
      JSON.stringify({
        event: "goals_tutor_call",
        session_id: sessionId,
        duration_ms: Date.now() - started,
        input_tokens: usage.input_tokens ?? null,
        cached_tokens: usage.cached_tokens ?? null,
        output_tokens: usage.output_tokens ?? null,
      }),
    );
  }
  if (!decision || replyUnreadable(decision.reply)) {
    decision = blankDecision();
  }

  let priorDrop: { reason: string; question: string } | null = null;
  const attached = itemDecision?.quick_check;
  const presentCheck = Boolean(attached && typeof attached === "object" && (attached as { present?: unknown }).present);
  if (goalsTurn && itemDecision && presentCheck && decision && !replyUnreadable(decision.reply)) {
    try {
      const preview = await api<{ kept?: boolean; reason?: string; question?: string }>(
        `/kc/tutor/sessions/${sessionId}/quick-check/preview`,
        {
          method: "POST",
          body: JSON.stringify({ reply: decision.reply, quick_check: attached }),
        },
      );
      if (preview.kept === false) {
        priorDrop = {
          reason: typeof preview.reason === "string" ? preview.reason : "",
          question: typeof preview.question === "string" ? preview.question : "",
        };
        const noCardDrop =
          priorDrop.reason.startsWith("intent_") ||
          priorDrop.reason === "stuck_needs_help" ||
          priorDrop.reason === "layer_already_shown" ||
          priorDrop.reason === "same_layer_after_correct" ||
          priorDrop.reason === "awaiting_own_words";
        const retryNote = noCardDrop
          ? [
              "The previous quick_check was refused, so no card opened.",
              priorDrop.reason ? `Refusal reason: ${priorDrop.reason}.` : "",
              priorDrop.question ? `Rejected question: ${priorDrop.question}` : "",
              "Do not attach a quick_check. Set quick_check.present to false.",
              "Do not tell the learner to try a card, choose an option, or pick from a card.",
              "Teach or hint in the reply and leave one next step the learner can type.",
            ]
              .filter(Boolean)
              .join(" ")
          : [
              "The previous quick_check was refused, so no card opened.",
              priorDrop.reason ? `Refusal reason: ${priorDrop.reason}.` : "",
              priorDrop.question ? `Rejected question: ${priorDrop.question}` : "",
              "Write a new unique question that is not a copy of any earlier tutor line or earlier check.",
              "Attach a valid quick_check with 3 or 4 distinct options, each at most 120 characters, a matching answer_text, and a real outcome id.",
              "Do not put the correct option in the reply. Ask the learner to choose from the card.",
            ]
              .filter(Boolean)
              .join(" ");
        const retry = await generateText({
          model: wrapLanguageModel({ model: languageModel(modelName), middleware: captureRequest }),
          instructions: `${bundle.system_prompt}\n\n${retryNote}`,
          prompt: childLine,
          temperature: bundle.temperature,
          output: Output.object({ schema: jsonSchema(bundle.response_schema) }),
          abortSignal: modelCallSignal(),
        });
        const retryUsage = readModelUsage(retry.usage);
        usage = {
          input_tokens: (usage.input_tokens ?? 0) + (retryUsage.input_tokens ?? 0),
          cached_tokens: (usage.cached_tokens ?? 0) + (retryUsage.cached_tokens ?? 0),
          output_tokens: (usage.output_tokens ?? 0) + (retryUsage.output_tokens ?? 0),
        };
        const raw = retry.output && typeof retry.output === "object" ? retry.output : retry.text ? JSON.parse(retry.text) : null;
        const recovered = raw && typeof raw === "object" && !Array.isArray(raw) ? (raw as Record<string, unknown>) : null;
        const recoveredReply = typeof recovered?.reply === "string" ? recovered.reply : "";
        if (recovered && !replyUnreadable(recoveredReply)) {
          itemDecision = recovered;
          goalsUnreadable = false;
          decision = {
            ...blankDecision(),
            reply: recoveredReply,
            safety_flag: typeof recovered.safety_flag === "string" ? recovered.safety_flag : "none",
          };
        }
      }
    } catch {
      // Keep the first tutor object. FastAPI still drops a bad check and rewrites the reply.
    }
  }

  let session: KcTutorSession & { replayed?: boolean; loop_result?: Record<string, unknown> | null; loop_decision?: string };
  try {
    session = await api<KcTutorSession & { loop_result?: Record<string, unknown> | null; loop_decision?: string }>(
      `/kc/tutor/sessions/${sessionId}/decision`,
      {
        method: "POST",
        body: JSON.stringify(
          goalsTurn
            ? {
                reply: decision.reply,
                decision: "stay",
                safety_flag: decision.safety_flag,
                reply_unreadable: goalsUnreadable || replyUnreadable(decision.reply),
                item_decision: itemDecision,
                ...(priorDrop
                  ? {
                      prior_dropped_check_reason: priorDrop.reason,
                      prior_dropped_check_question: priorDrop.question,
                    }
                  : {}),
                ...(turnId ? { turn_id: turnId } : {}),
              }
            : turnId
              ? { ...decision, turn_id: turnId }
              : decision,
        ),
      },
    );
  } catch (error) {
    const message = error instanceof Error ? error.message : "Could not apply that decision.";
    await releaseClaim(sessionId, turnId);
    return new Response(message, { status: error instanceof ApiError && error.status === 409 ? 409 : 502 });
  }
  // Two in-flight calls can finish together. Record actual provider usage for
  // both, attaching only the winning decision to the saved learner turn.
  const messageId = session.replayed ? null : newTutorMessageId(bundle.messages, session.messages);
  const stored = captured ?? {
    system_prompt: bundle.system_prompt,
    messages: [{ role: "user", content: childLine }],
    model: modelName,
  };
  const saved = await finishSavedTurn(session, async () => {
    await api(`/kc/sessions/${sessionId}/model-prompts`, {
      method: "POST",
      body: JSON.stringify({
        system_prompt: stored.system_prompt,
        messages: stored.messages,
        model: stored.model,
        message_id: messageId,
        rubric_met: decision.rubric_met,
        misconception: decision.misconception,
        decision: {
          ...decision,
          loop_result: session.replayed ? null : session.loop_result ?? null,
          loop_decision: session.replayed ? "" : session.loop_decision || "",
        },
      }),
    });
    await api(`/kc/sessions/${sessionId}/token-usage`, {
      method: "POST",
      body: JSON.stringify({
        kind: "answer",
        model: stored.model,
        message_id: messageId,
        ...usage,
      }),
    });
  });
  if (saved.replayed) return Response.json(saved);
  if (!goalsTurn && saved.unit_complete && saved.graph2_judge_pending) {
    schedulePostCloseTask(async () => {
      await runPostCloseJudge(sessionId, modelName);
    });
  }
  return Response.json({
    ...saved,
    loop_result: saved.loop_result ?? null,
    loop_decision: saved.loop_decision || decision.decision,
  });
}
