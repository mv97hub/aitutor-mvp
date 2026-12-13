import { apiBase } from "./api.ts";
import { QWEN_ASR_MODEL } from "./qwen-voices.ts";
import { embeddedDesktopForbiddenResponse, isEmbeddedDesktopRequest } from "./speech-capabilities.ts";

const OPENROUTER_TRANSCRIPTIONS_URL = "https://openrouter.ai/api/v1/audio/transcriptions";
export const MAX_ASR_BYTES = Math.round(2.5 * 1024 * 1024); // 2.5 MB
export const MAX_ASR_DURATION_MS = 60_000; // 60 seconds
const ASR_TIMEOUT_MS = 20_000;

export type AsrHandlerDeps = {
  fetchImpl?: typeof fetch;
  apiKey?: string;
  apiBaseUrl?: string;
  timeoutMs?: number;
  awaitBackground?: boolean;
};

function inferAudioFormat(mimeType: string, filename: string): string {
  const mime = (mimeType || "").toLowerCase();
  const name = (filename || "").toLowerCase();
  if (mime.includes("wav") || name.endsWith(".wav")) return "wav";
  if (mime.includes("webm") || name.endsWith(".webm")) return "webm";
  if (mime.includes("ogg") || name.endsWith(".ogg")) return "ogg";
  if (mime.includes("mpeg") || mime.includes("mp3") || name.endsWith(".mp3")) return "mp3";
  if (mime.includes("mp4") || mime.includes("m4a") || name.endsWith(".m4a")) return "m4a";
  return "wav";
}

function estimateAsrTokens(durationMs: number, transcript: string): { inputTokens: number; outputTokens: number } {
  const sec = Math.max(1, durationMs > 0 ? durationMs / 1000 : 3);
  const inputTokens = Math.max(16, Math.round(sec * 16.5));
  const words = transcript.trim() ? transcript.trim().split(/\s+/).length : 0;
  const outputTokens = Math.max(1, Math.round(words * 1.4));
  return { inputTokens, outputTokens };
}

/** Ephemeral zero-storage child ASR transcription handler (Decisions D6, D7).
 * Holds audio strictly in volatile RAM, sends provider.data_collection="deny",
 * wipes buffer in finally{}, and writes 0 audio bytes to disk, Postgres, or logs.
 */
export async function handleAsrPost(req: Request, deps: AsrHandlerDeps = {}): Promise<Response> {
  if (isEmbeddedDesktopRequest(req)) {
    return embeddedDesktopForbiddenResponse();
  }

  let form: FormData;
  try {
    form = await req.formData();
  } catch {
    return Response.json({ detail: "Expected multipart/form-data with audio." }, { status: 400 });
  }

  const audioField = form.get("audio");
  const studentId = String(form.get("studentId") || "").trim();
  const surface = String(form.get("surface") || "lesson").trim().toLowerCase();
  const courseId = String(form.get("courseId") || "").trim();
  const sessionId = String(form.get("sessionId") || "").trim();
  const durationMsRaw = Number(form.get("durationMs") || 0);
  const durationMs = Number.isFinite(durationMsRaw) && durationMsRaw > 0 ? Math.round(durationMsRaw) : 0;

  if (!audioField || typeof audioField === "string") {
    return Response.json({ detail: "Missing audio clip." }, { status: 422 });
  }
  if (!studentId) {
    return Response.json({ detail: "Missing studentId." }, { status: 422 });
  }
  if (durationMs > MAX_ASR_DURATION_MS) {
    return Response.json({ detail: "Voice clips must be 60 seconds or shorter." }, { status: 422 });
  }
  if (audioField.size === 0) {
    return Response.json({ detail: "No audio was captured. Try speaking again." }, { status: 422 });
  }
  if (audioField.size > MAX_ASR_BYTES) {
    return Response.json({ detail: "Audio clip exceeds the 2.5 MB maximum." }, { status: 413 });
  }

  const fetchImpl = deps.fetchImpl ?? globalThis.fetch;
  const backendUrl = (deps.apiBaseUrl ?? apiBase()).replace(/\/$/, "");

  // 1. Fail-closed parent speech policy + spoiler-quarantined ASR context hint
  let contextHint = "";
  try {
    const qs = new URLSearchParams({ student_id: studentId, surface });
    if (courseId) qs.set("course_id", courseId);
    if (sessionId) qs.set("session_id", sessionId);
    const ctxRes = await fetchImpl(`${backendUrl}/kc/speech/context?${qs.toString()}`, {
      cache: "no-store",
    });
    if (!ctxRes.ok) {
      return Response.json(
        { detail: "Could not verify voice permissions right now.", code: "ASR_POLICY_UNAVAILABLE" },
        { status: 502 },
      );
    }
    const ctx = (await ctxRes.json()) as {
      asr_enabled?: boolean;
      context_hint?: string;
    };
    if (ctx.asr_enabled !== true) {
      return Response.json(
        { detail: "Microphone input is turned off by parent settings.", code: "ASR_DISABLED_BY_POLICY" },
        { status: 403 },
      );
    }
    contextHint = String(ctx.context_hint || "").trim().slice(0, 180);
  } catch {
    return Response.json(
      { detail: "Could not verify voice permissions right now.", code: "ASR_POLICY_UNAVAILABLE" },
      { status: 502 },
    );
  }

  const apiKey = (deps.apiKey ?? process.env.OPENROUTER_API_KEY ?? "").trim();
  if (!apiKey) {
    return Response.json(
      { detail: "Voice typing is temporarily unavailable — try typing below!", code: "ASR_UNAVAILABLE" },
      { status: 503 },
    );
  }

  // 2. Read audio strictly into volatile RAM and zero-fill in finally{}
  const rawBuffer = await audioField.arrayBuffer();
  const audioBytes = new Uint8Array(rawBuffer);
  if (audioBytes.byteLength === 0) {
    return Response.json({ detail: "No audio was captured. Try speaking again." }, { status: 422 });
  }
  if (audioBytes.byteLength > MAX_ASR_BYTES) {
    audioBytes.fill(0);
    return Response.json({ detail: "Audio clip exceeds the 2.5 MB maximum." }, { status: 413 });
  }

  let transcript = "";
  let inputTokens = 0;
  let outputTokens = 0;

  try {
    const format = inferAudioFormat(audioField.type, "name" in audioField ? String(audioField.name || "") : "");
    const base64Audio = Buffer.from(audioBytes).toString("base64");
    const payload: Record<string, unknown> = {
      model: QWEN_ASR_MODEL,
      input_audio: {
        data: base64Audio,
        format,
      },
      language: "en",
      response_format: "json",
      provider: {
        data_collection: "deny",
        allow_fallbacks: false,
      },
    };
    if (contextHint) {
      payload.prompt = contextHint;
    }

    const upstream = await fetchImpl(OPENROUTER_TRANSCRIPTIONS_URL, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${apiKey}`,
        "Content-Type": "application/json",
        "HTTP-Referer": "https://kindercomputers.com",
        "X-Title": "Kinder Computers AI Tutor",
      },
      body: JSON.stringify(payload),
      signal: AbortSignal.timeout(deps.timeoutMs ?? ASR_TIMEOUT_MS),
    });

    if (!upstream.ok) {
      const errHint = (await upstream.text().catch(() => "")).slice(0, 120).replace(/\s+/g, " ");
      console.warn("[speech/asr] upstream error", { status: upstream.status, errHint });
      return Response.json(
        { detail: "Could not hear that clearly — try again or type your answer!", code: "ASR_UPSTREAM_ERROR" },
        { status: 503, headers: { "X-ASR-Failure-Stage": `http-${upstream.status}` } },
      );
    }

    const parsed = (await upstream.json()) as {
      text?: string;
      usage?: { input_tokens?: number; output_tokens?: number; prompt_tokens?: number; completion_tokens?: number };
    };
    transcript = String(parsed.text || "").trim();
    const est = estimateAsrTokens(durationMs, transcript);
    inputTokens = Number(parsed.usage?.input_tokens ?? parsed.usage?.prompt_tokens ?? est.inputTokens) || est.inputTokens;
    outputTokens = Number(parsed.usage?.output_tokens ?? parsed.usage?.completion_tokens ?? est.outputTokens) || est.outputTokens;
  } catch (err) {
    const reason = err instanceof Error && (err.name === "TimeoutError" || err.name === "AbortError") ? "timeout" : "network";
    console.warn("[speech/asr] upstream exception", { reason });
    return Response.json(
      { detail: "Could not hear that clearly — try again or type your answer!", code: "ASR_UPSTREAM_ERROR" },
      { status: 503, headers: { "X-ASR-Failure-Stage": reason } },
    );
  } finally {
    // Wipe ephemeral child audio buffer from RAM immediately.
    audioBytes.fill(0);
  }

  // 3. Log billed ASR token counts (0 audio bytes ever sent)
  const logUsage = async () => {
    try {
      await fetchImpl(`${backendUrl}/kc/speech/usage`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          student_id: studentId,
          session_id: sessionId || null,
          course_id: courseId || null,
          kind: "asr",
          model: QWEN_ASR_MODEL,
          input_tokens: inputTokens,
          output_tokens: outputTokens,
          cached_tokens: 0,
        }),
      });
    } catch {
      // Non-blocking telemetry
    }
  };

  if (deps.awaitBackground) {
    await logUsage();
  } else {
    void logUsage();
  }

  return Response.json({ text: transcript, duration_ms: durationMs });
}
