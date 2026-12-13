import { apiBase } from "./api.ts";
import {
  QWEN_TTS_FALLBACK_MODEL,
  QWEN_TTS_PRIMARY_MODEL,
  buildTtsNextInput,
  clampSpeechSpeed,
  estimateSpeechTokens,
  formatSpeedKey,
  resolvePresetSpec,
  sanitizeTextForSpeech,
  ttsCacheKey,
} from "./qwen-voices.ts";
import { embeddedDesktopForbiddenResponse, isEmbeddedDesktopRequest } from "./speech-capabilities.ts";
import { EPHEMERAL_TURN_TTL_MS, TtsLruCache, sharedTtsLruCache } from "./tts-lru-cache.ts";

const OPENROUTER_SPEECH_URL = "https://openrouter.ai/api/v1/audio/speech";
const PRIMARY_TIMEOUT_MS = 8_000;
const FALLBACK_TIMEOUT_MS = 12_000;
const MAX_PG_CACHE_BYTES = 512 * 1024;

export type TtsHandlerDeps = {
  fetchImpl?: typeof fetch;
  apiKey?: string;
  apiBaseUrl?: string;
  lru?: TtsLruCache;
  primaryTimeoutMs?: number;
  fallbackTimeoutMs?: number;
  awaitBackground?: boolean;
};

type TtsRequestBody = {
  text?: string;
  studentId?: string;
  courseId?: string;
  sessionId?: string;
  surface?: string;
  presetId?: string;
  speed?: number;
  cacheScope?: "shared_static" | "ephemeral_turn";
};

function mergeBytes(chunks: Uint8Array[]): Uint8Array {
  const total = chunks.reduce((sum, c) => sum + c.byteLength, 0);
  const out = new Uint8Array(total);
  let offset = 0;
  for (const chunk of chunks) {
    out.set(chunk, offset);
    offset += chunk.byteLength;
  }
  return out;
}

async function readStreamBytes(stream: ReadableStream<Uint8Array>, maxBytes: number): Promise<Uint8Array | null> {
  const reader = stream.getReader();
  const chunks: Uint8Array[] = [];
  let total = 0;
  try {
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      if (value) {
        total += value.byteLength;
        if (total > maxBytes) return null;
        chunks.push(value);
      }
    }
    return total > 0 ? mergeBytes(chunks) : null;
  } catch {
    return null;
  } finally {
    reader.releaseLock();
  }
}

export async function handleTtsPost(req: Request, deps: TtsHandlerDeps = {}): Promise<Response> {
  if (isEmbeddedDesktopRequest(req)) {
    return embeddedDesktopForbiddenResponse();
  }

  let body: TtsRequestBody;
  try {
    body = (await req.json()) as TtsRequestBody;
  } catch {
    return Response.json({ detail: "Expected JSON body with text." }, { status: 400 });
  }

  const cleanText = sanitizeTextForSpeech(String(body.text || ""));
  if (!cleanText) {
    return Response.json({ detail: "Nothing readable to speak." }, { status: 422 });
  }

  const fetchImpl = deps.fetchImpl ?? globalThis.fetch;
  const backendUrl = (deps.apiBaseUrl ?? apiBase()).replace(/\/$/, "");
  const lru = deps.lru ?? sharedTtsLruCache;
  const cacheScope = body.cacheScope === "shared_static" ? "shared_static" : "ephemeral_turn";
  const surface = (body.surface || "lesson").trim().toLowerCase();

  let effectivePresetId = body.presetId;
  let effectiveSpeed = body.speed;

  // Enforce server-side parent speech policy when studentId is provided.
  if (body.studentId) {
    try {
      const qs = new URLSearchParams({ student_id: body.studentId, surface });
      if (body.courseId) qs.set("course_id", body.courseId);
      if (body.sessionId) qs.set("session_id", body.sessionId);
      const policyRes = await fetchImpl(`${backendUrl}/kc/speech/context?${qs.toString()}`, {
        cache: "no-store",
      });
      if (policyRes.ok) {
        const policy = (await policyRes.json()) as {
          tts_enabled?: boolean;
          voice_preset?: string;
          tts_speed?: number;
        };
        if (policy.tts_enabled === false) {
          return Response.json(
            { detail: "Voice read-aloud is turned off by parent settings.", code: "TTS_DISABLED_BY_POLICY" },
            { status: 403 },
          );
        }
        if (!effectivePresetId && policy.voice_preset) effectivePresetId = policy.voice_preset;
        if (effectiveSpeed === undefined && typeof policy.tts_speed === "number") {
          effectiveSpeed = policy.tts_speed;
        }
      }
    } catch {
      // If policy lookup transiently fails, continue with requested defaults so read-aloud degrades gracefully.
    }
  }

  const preset = resolvePresetSpec(effectivePresetId);
  const speed = clampSpeechSpeed(effectiveSpeed ?? 1.0);
  const speedStr = formatSpeedKey(speed);
  const cacheKey = ttsCacheKey(QWEN_TTS_PRIMARY_MODEL, preset.id, speed, cleanText);

  // Tier 1: Process RAM LRU (< 1 ms, $0)
  const ramHit = lru.get(cacheKey);
  if (ramHit) {
    return new Response(Buffer.from(ramHit.bytes), {
      status: 200,
      headers: {
        "Content-Type": ramHit.mimeType,
        "X-TTS-Cache": "HIT-RAM",
        "X-TTS-Model": ramHit.model,
        "X-TTS-Fallback": "0",
        "Cache-Control": "private, max-age=3600",
      },
    });
  }

  // Tier 2: Shared static Postgres BYTEA cache (for shared curriculum text only)
  if (cacheScope === "shared_static") {
    try {
      const pgRes = await fetchImpl(`${backendUrl}/kc/speech/tts-cache/${cacheKey}`, {
        cache: "no-store",
      });
      if (pgRes.ok) {
        const buf = new Uint8Array(await pgRes.arrayBuffer());
        if (buf.byteLength > 0) {
          const mimeType = pgRes.headers.get("content-type") || "audio/mpeg";
          const model = pgRes.headers.get("x-tts-model") || QWEN_TTS_PRIMARY_MODEL;
          lru.set(cacheKey, { bytes: buf, mimeType, model, ttlMs: null });
          return new Response(Buffer.from(buf), {
            status: 200,
            headers: {
              "Content-Type": mimeType,
              "X-TTS-Cache": "HIT-PG",
              "X-TTS-Model": model,
              "X-TTS-Fallback": "0",
              "Cache-Control": "public, max-age=86400",
            },
          });
        }
      }
    } catch {
      // Cache miss or backend unreachable -> fall through to synthesis
    }
  }

  const apiKey = (deps.apiKey ?? process.env.OPENROUTER_API_KEY ?? "").trim();
  if (!apiKey) {
    return Response.json(
      { detail: "Voice playback is temporarily resting — keep reading below!", code: "TTS_UNAVAILABLE" },
      { status: 503, headers: { "X-TTS-Failure-Stage": "missing-key" } },
    );
  }

  const callOpenRouterTts = async (
    model: string,
    isFallback: boolean,
  ): Promise<{ res: Response | null; reason: string }> => {
    const timeoutMs = isFallback
      ? (deps.fallbackTimeoutMs ?? FALLBACK_TIMEOUT_MS)
      : (deps.primaryTimeoutMs ?? PRIMARY_TIMEOUT_MS);
    const isPromptDrivenNext = model.includes("tts-next");
    const payload = isPromptDrivenNext
      ? {
          model,
          input: buildTtsNextInput(preset, cleanText),
          response_format: "mp3",
          speed,
          stream_format: "audio",
          provider: { data_collection: "deny", allow_fallbacks: false },
        }
      : {
          model,
          voice: preset.flashVoice,
          instructions: preset.stylePrompt,
          input: cleanText,
          response_format: "mp3",
          speed,
          stream_format: "audio",
          provider: { data_collection: "deny", allow_fallbacks: false },
        };

    try {
      const res = await fetchImpl(OPENROUTER_SPEECH_URL, {
        method: "POST",
        headers: {
          Authorization: `Bearer ${apiKey}`,
          "Content-Type": "application/json",
          "HTTP-Referer": "https://kindercomputers.com",
          "X-Title": "Kinder Computers AI Tutor",
        },
        body: JSON.stringify(payload),
        signal: AbortSignal.timeout(timeoutMs),
      });
      if (!res.ok) {
        const errHint = (await res.text().catch(() => "")).slice(0, 120).replace(/\s+/g, " ");
        console.warn("[speech/tts] upstream error", { model, status: res.status, errHint });
        return { res: null, reason: `http-${res.status}` };
      }
      return { res, reason: "ok" };
    } catch (err) {
      const reason = err instanceof Error && (err.name === "TimeoutError" || err.name === "AbortError") ? "timeout" : "network";
      console.warn("[speech/tts] upstream exception", { model, reason });
      return { res: null, reason };
    }
  };

  let usedModel = QWEN_TTS_PRIMARY_MODEL;
  let usedFallback = false;
  const primaryAttempt = await callOpenRouterTts(QWEN_TTS_PRIMARY_MODEL, false);
  let upstream = primaryAttempt.res;
  let fallbackReason = "skipped";
  if (!upstream) {
    usedModel = QWEN_TTS_FALLBACK_MODEL;
    usedFallback = true;
    const fallbackAttempt = await callOpenRouterTts(QWEN_TTS_FALLBACK_MODEL, true);
    upstream = fallbackAttempt.res;
    fallbackReason = fallbackAttempt.reason;
  }

  if (!upstream) {
    return Response.json(
      { detail: "Voice playback is temporarily resting — keep reading below!", code: "TTS_UNAVAILABLE" },
      {
        status: 503,
        headers: { "X-TTS-Failure-Stage": `primary:${primaryAttempt.reason},fallback:${fallbackReason}` },
      },
    );
  }

  const mimeType = (upstream.headers.get("content-type") || "audio/mpeg").split(";")[0].trim() || "audio/mpeg";
  const saveAndLog = async (bytes: Uint8Array | null) => {
    if (bytes && bytes.byteLength > 0 && bytes.byteLength <= MAX_PG_CACHE_BYTES) {
      lru.set(cacheKey, {
        bytes,
        mimeType,
        model: usedModel,
        ttlMs: cacheScope === "shared_static" ? null : EPHEMERAL_TURN_TTL_MS,
      });
      if (cacheScope === "shared_static" && !usedFallback) {
        try {
          await fetchImpl(`${backendUrl}/kc/speech/tts-cache/${cacheKey}`, {
            method: "PUT",
            headers: {
              "Content-Type": mimeType,
              "X-TTS-Model": usedModel,
              "X-TTS-Preset": preset.id,
              "X-TTS-Speed": speedStr,
            },
            body: Buffer.from(bytes),
          });
        } catch {
          // Non-blocking cache write failure
        }
      }
    }
    if (body.studentId) {
      const est = estimateSpeechTokens(cleanText);
      try {
        await fetchImpl(`${backendUrl}/kc/speech/usage`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            student_id: body.studentId,
            session_id: body.sessionId || null,
            course_id: body.courseId || null,
            kind: "tts",
            model: usedModel,
            input_tokens: est.inputTokens,
            output_tokens: est.outputTokens,
            cached_tokens: 0,
          }),
        });
      } catch {
        // Non-blocking telemetry failure
      }
    }
  };

  const responseHeaders = {
    "Content-Type": mimeType,
    "X-TTS-Cache": "MISS",
    "X-TTS-Model": usedModel,
    "X-TTS-Fallback": usedFallback ? "1" : "0",
    "Cache-Control": cacheScope === "shared_static" ? "public, max-age=86400" : "private, max-age=900",
  };

  if (upstream.body && !deps.awaitBackground) {
    const [clientStream, cacheStream] = upstream.body.tee();
    void readStreamBytes(cacheStream, MAX_PG_CACHE_BYTES).then(saveAndLog);
    return new Response(clientStream, { status: 200, headers: responseHeaders });
  }

  const collected = new Uint8Array(await upstream.arrayBuffer());
  if (deps.awaitBackground) {
    await saveAndLog(collected);
  } else {
    void saveAndLog(collected);
  }
  return new Response(Buffer.from(collected), { status: 200, headers: responseHeaders });
}
