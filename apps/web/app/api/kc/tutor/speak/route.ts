import { api } from "@/lib/api";
import type { KcTutorSession } from "@/lib/kc";
import { isKcModel, kcModel, missingKeyMessage, modelForCall } from "@/lib/kc-models";
import type { ModelUsageCounts } from "@/lib/model-usage";
import { generateTutorObject, streamTutorObject } from "@/lib/tutor-model-call";
import { SAFE_STREAM_REPLY, publicTutorReply, replyNeedsCheckPreview, tutorStreamResponse, wantsTutorStream } from "@/lib/tutor-reply-stream";

export const runtime = "nodejs";
export const maxDuration = 60;

const SPEAK_PROMPT =
  "Say the opening now. This is the only message for this change. Ask the new question if this step opens with one. Give no cue. Do not praise what came before. Never say the word block to the learner. Return the decision object.";

type PromptBundle = {
  system_prompt: string;
  response_schema: Record<string, unknown>;
  temperature: number;
  recipe: string;
  step: number;
  step_label: string;
  user_message?: string;
  tutor_model?: string;
  model?: string;
  lesson_messages?: { role: "user" | "assistant"; content: string }[];
};

type Decision = {
  reply?: string;
  generated_mcq?: Record<string, unknown> | null;
  safety_flag?: string;
};

function openingPromptSafe(recipe: string, userMessage?: string): string {
  return recipe === "item_walk" ? userMessage?.trim() || "Open the lesson." : SPEAK_PROMPT;
}

export async function POST(req: Request) {
  let body: { sessionId?: string; model?: string; turnId?: string; revision?: number; stream?: boolean };
  try {
    body = (await req.json()) as { sessionId?: string; model?: string; turnId?: string; revision?: number; stream?: boolean };
  } catch {
    return new Response("Expected JSON with sessionId.", { status: 400 });
  }
  const sessionId = body.sessionId;
  const turnId = typeof body.turnId === "string" ? body.turnId.trim() : "";
  const revision = typeof body.revision === "number" ? body.revision : 0;
  if (!sessionId) return new Response("sessionId is required.", { status: 400 });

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

  let bundle: PromptBundle;
  try {
    bundle = await api<PromptBundle>(`/kc/tutor/sessions/${sessionId}/prompt`);
  } catch (error) {
    const message = error instanceof Error ? error.message : "Could not load the prompt.";
    return new Response(message, { status: 502 });
  }

  if (turnId) {
    try {
      const claim = await api<{
        replayed?: boolean;
        held?: boolean;
        session?: KcTutorSession;
      }>(`/kc/tutor/sessions/${sessionId}/speech`, {
        method: "POST",
        body: JSON.stringify({ phase: "claim", turn_id: turnId, revision, content: "" }),
      });
      if (claim.replayed && claim.session) return Response.json(claim.session);
      if (claim.held) return new Response("The opening is already in progress.", { status: 409 });
    } catch (error) {
      const message = error instanceof Error ? error.message : "Could not claim this opening.";
      return new Response(message, { status: 502 });
    }
  }

  const modelName =
    called && isKcModel(called) ? called : kcModel(bundle.tutor_model ?? bundle.model ?? prior.tutor_model);
  const missingKey = missingKeyMessage(modelName);
  if (missingKey) {
    return new Response(missingKey, {
      status: 503,
      headers: { "Content-Type": "text/plain; charset=utf-8" },
    });
  }

  const goalsTurn = prior.recipe === "item_walk";
  const streamReply = goalsTurn && wantsTutorStream(req, body);

  const finishSpeak = async (onReply?: (text: string) => void) => {
    let spoken = "";
    let safetyFlag = "none";
    let generatedMcq: Record<string, unknown> | null = null;
    let decision: Decision | null = null;
    let itemDecision: Record<string, unknown> | null = null;
    let usage: ModelUsageCounts;
    let captured = null as { system_prompt: string; messages: unknown; model: string } | null;
    let heldReply = "";
    let shownReply = "";
    const showReply = onReply
      ? (text: string) => {
          if (replyNeedsCheckPreview(text)) {
            heldReply = text;
            return;
          }
          shownReply = text;
          onReply(text);
        }
      : undefined;
    try {
      const openingPrompt =
        prior.recipe === "item_walk" ? bundle.user_message?.trim() || "Open the lesson." : SPEAK_PROMPT;
      const result = goalsTurn
        ? await streamTutorObject({
            modelName,
            systemPrompt: bundle.system_prompt,
            prompt: openingPrompt,
            temperature: bundle.temperature,
            schema: bundle.response_schema,
            lessonMessages: bundle.lesson_messages,
            onReply: showReply,
          })
        : await generateTutorObject({
            modelName,
            systemPrompt: bundle.system_prompt,
            prompt: openingPrompt,
            temperature: bundle.temperature,
            schema: bundle.response_schema,
            lessonMessages: bundle.lesson_messages,
          });
      usage = result.usage;
      captured = result.captured;
      decision = (result.output as Decision | undefined) ?? null;
      if (prior.recipe === "item_walk" && result.output && typeof result.output === "object") {
        itemDecision = result.output as Record<string, unknown>;
      }
      spoken = (decision?.reply || result.text || "").trim();
      safetyFlag = typeof decision?.safety_flag === "string" && decision.safety_flag ? decision.safety_flag : "none";
      const generated = decision?.generated_mcq;
      if (generated && typeof generated === "object" && !Array.isArray(generated) && generated.choices) {
        generatedMcq = generated;
      }
    } catch (error) {
      const message = error instanceof Error ? error.message : "The tutor could not say this step.";
      return new Response(message, { status: 502 });
    }
    if (!spoken) {
      return new Response("The tutor did not say this step.", { status: 502 });
    }
    if (onReply && goalsTurn) {
      const attached = itemDecision?.quick_check;
      const presentCheck = Boolean(attached && typeof attached === "object" && (attached as { present?: unknown }).present);
      if (heldReply || presentCheck || replyNeedsCheckPreview(spoken)) {
        try {
          const preview = await api<{ kept?: boolean; reply?: string }>(
            `/kc/tutor/sessions/${sessionId}/quick-check/preview`,
            {
              method: "POST",
              body: JSON.stringify({ reply: spoken, quick_check: attached }),
            },
          );
          const visible = publicTutorReply(
            typeof preview.reply === "string" && preview.reply.trim() ? preview.reply : heldReply || spoken,
            attached,
          );
          if (visible && visible !== shownReply) onReply(visible);
        } catch {
          const raw = heldReply || spoken;
          const fallback = replyNeedsCheckPreview(raw) ? SAFE_STREAM_REPLY : publicTutorReply(raw, attached);
          if (fallback && fallback !== shownReply) onReply(fallback);
        }
      } else if (!shownReply) {
        const visible = publicTutorReply(spoken, attached);
        if (visible) onReply(visible);
      }
    }

    let session: KcTutorSession;
    const stored = captured ?? {
      system_prompt: bundle.system_prompt,
      messages: [
        ...(Array.isArray(bundle.lesson_messages) ? bundle.lesson_messages : []),
        { role: "user", content: openingPromptSafe(prior.recipe, bundle.user_message) },
      ],
      model: modelName,
    };
    try {
      session = await api<KcTutorSession>(`/kc/tutor/sessions/${sessionId}/speech/complete`, {
        method: "POST",
        body: JSON.stringify({
          ...(turnId
            ? {
                phase: "commit",
                turn_id: turnId,
                revision,
                content: spoken,
                generated_mcq: generatedMcq,
                safety_flag: safetyFlag,
                ...(prior.recipe === "item_walk" ? { item_decision: itemDecision } : {}),
              }
            : {
                content: spoken,
                generated_mcq: generatedMcq,
                safety_flag: safetyFlag,
                ...(prior.recipe === "item_walk" ? { item_decision: itemDecision } : {}),
              }),
          system_prompt: stored.system_prompt,
          log_messages: stored.messages,
          model: stored.model,
          input_tokens: usage.input_tokens ?? 0,
          output_tokens: usage.output_tokens ?? 0,
          cached_tokens: usage.cached_tokens ?? 0,
          log_decision: decision ?? null,
        }),
      });
    } catch (error) {
      const message = error instanceof Error ? error.message : "Could not store that step.";
      return new Response(message, { status: 502 });
    }
    return session;
  };

  if (streamReply) {
    return tutorStreamResponse(async (send) => {
      const saved = await finishSpeak((text) => send({ event: "reply", text }));
      if (saved instanceof Response) {
        send({ event: "error", message: (await saved.text()).trim() || "The tutor could not say this step." });
        return;
      }
      send({ event: "session", session: saved });
    });
  }
  const saved = await finishSpeak();
  if (saved instanceof Response) return saved;
  return Response.json(saved);
}
