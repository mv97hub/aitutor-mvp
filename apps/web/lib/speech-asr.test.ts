import assert from "node:assert/strict";
import test from "node:test";

import { handleAsrPost, MAX_ASR_BYTES } from "./speech-asr-handler.ts";
import { downsampleTo16k, encodeMonoPcmWav } from "./wav-encoder.ts";

function makeAudioForm(
  bytes: Uint8Array,
  fields: Record<string, string> = {},
  filename = "clip.wav",
  mimeType = "audio/wav",
): FormData {
  const form = new FormData();
  form.set("audio", new Blob([bytes], { type: mimeType }), filename);
  form.set("studentId", fields.studentId ?? "11111111-1111-4111-8111-111111111111");
  form.set("surface", fields.surface ?? "lesson");
  if (fields.courseId) form.set("courseId", fields.courseId);
  if (fields.sessionId) form.set("sessionId", fields.sessionId);
  if (fields.durationMs) form.set("durationMs", fields.durationMs);
  return form;
}

test("test_asr_rejects_when_parent_sets_listen_only_or_off: blocks Electron UA and listen_only/off policy with 403 and 0 OpenRouter calls", async () => {
  let openRouterCalls = 0;
  let policyMode: "listen_only" | "off" = "listen_only";

  const mockFetch = (async (input: string | URL | Request) => {
    const url = String(input);
    if (url.includes("/kc/speech/context")) {
      return Response.json({
        speech_mode: policyMode,
        tts_enabled: policyMode === "listen_only",
        asr_enabled: false,
        context_hint: "Course: Living Ecosystems.",
      });
    }
    if (url === "https://openrouter.ai/api/v1/audio/transcriptions") {
      openRouterCalls += 1;
      return Response.json({ text: "should never run" });
    }
    return new Response("not found", { status: 404 });
  }) as typeof fetch;

  // 1. Electron UA rejected immediately (403)
  const wav = encodeMonoPcmWav(new Float32Array(1600), 16000);
  const resElectron = await handleAsrPost(
    new Request("http://localhost:3000/api/kc/speech/asr", {
      method: "POST",
      headers: { "User-Agent": "Mozilla/5.0 Electron/44.9.1" },
      body: makeAudioForm(wav),
    }),
    { fetchImpl: mockFetch, apiKey: "test-key", apiBaseUrl: "http://api.local" },
  );
  assert.equal(resElectron.status, 403);

  // 2. Parent listen_only rejected (403)
  policyMode = "listen_only";
  const resListenOnly = await handleAsrPost(
    new Request("http://localhost:3000/api/kc/speech/asr", {
      method: "POST",
      headers: { "User-Agent": "Mozilla/5.0 Chrome/136" },
      body: makeAudioForm(wav),
    }),
    { fetchImpl: mockFetch, apiKey: "test-key", apiBaseUrl: "http://api.local" },
  );
  assert.equal(resListenOnly.status, 403);

  // 3. Parent off rejected (403)
  policyMode = "off";
  const resOff = await handleAsrPost(
    new Request("http://localhost:3000/api/kc/speech/asr", {
      method: "POST",
      headers: { "User-Agent": "Mozilla/5.0 Chrome/136" },
      body: makeAudioForm(wav),
    }),
    { fetchImpl: mockFetch, apiKey: "test-key", apiBaseUrl: "http://api.local" },
  );
  assert.equal(resOff.status, 403);
  assert.equal(openRouterCalls, 0);
});

test("test_asr_enforces_size_and_duration_caps: rejects empty (422), >2.5MB (413), and >60s duration (422)", async () => {
  const noopFetch = (async () => new Response("unexpected", { status: 500 })) as typeof fetch;

  // Empty audio -> 422
  const rEmpty = await handleAsrPost(
    new Request("http://localhost:3000/api/kc/speech/asr", {
      method: "POST",
      headers: { "User-Agent": "Mozilla/5.0 Chrome/136" },
      body: makeAudioForm(new Uint8Array(0)),
    }),
    { fetchImpl: noopFetch, apiKey: "test-key", apiBaseUrl: "http://api.local" },
  );
  assert.equal(rEmpty.status, 422);

  // > 2.5 MB -> 413
  const rBig = await handleAsrPost(
    new Request("http://localhost:3000/api/kc/speech/asr", {
      method: "POST",
      headers: { "User-Agent": "Mozilla/5.0 Chrome/136" },
      body: makeAudioForm(new Uint8Array(MAX_ASR_BYTES + 1)),
    }),
    { fetchImpl: noopFetch, apiKey: "test-key", apiBaseUrl: "http://api.local" },
  );
  assert.equal(rBig.status, 413);

  // > 60s -> 422
  const wav = encodeMonoPcmWav(new Float32Array(800), 16000);
  const rLong = await handleAsrPost(
    new Request("http://localhost:3000/api/kc/speech/asr", {
      method: "POST",
      headers: { "User-Agent": "Mozilla/5.0 Chrome/136" },
      body: makeAudioForm(wav, { durationMs: "65000" }),
    }),
    { fetchImpl: noopFetch, apiKey: "test-key", apiBaseUrl: "http://api.local" },
  );
  assert.equal(rLong.status, 422);
});

test("test_asr_ephemeral_transcription_zero_disk_or_db_persistence: calls qwen-audio-3.1-asr-flash with data_collection=deny, spoiler-safe prompt & logs asr usage", async () => {
  // Verify PCM WAV header and 48k -> 16k downsampling
  const down = downsampleTo16k(new Float32Array(4800), 48000);
  assert.equal(down.length, 1600);
  const wav = encodeMonoPcmWav(down, 16000);
  assert.equal(String.fromCharCode(...wav.slice(0, 4)), "RIFF");
  assert.equal(String.fromCharCode(...wav.slice(8, 12)), "WAVE");

  const openRouterPayloads: Array<Record<string, unknown>> = [];
  const usagePayloads: Array<Record<string, unknown>> = [];
  const dbAudioWrites: string[] = [];

  const mockFetch = (async (input: string | URL | Request, init?: RequestInit) => {
    const url = String(input);
    if (url.includes("/kc/speech/tts-cache/")) {
      dbAudioWrites.push(url);
      return new Response("forbidden", { status: 500 });
    }
    if (url.includes("/kc/speech/context")) {
      return Response.json({
        speech_mode: "two_way",
        tts_enabled: true,
        asr_enabled: true,
        context_hint: "Course: Living Ecosystems.",
      });
    }
    if (url.includes("/kc/speech/usage")) {
      usagePayloads.push(JSON.parse(String(init?.body || "{}")));
      return Response.json({ ok: true });
    }
    if (url === "https://openrouter.ai/api/v1/audio/transcriptions") {
      openRouterPayloads.push(JSON.parse(String(init?.body || "{}")));
      return Response.json({
        text: "Sea otters keep urchins from eating all the kelp.",
        usage: { input_tokens: 240, output_tokens: 18 },
      });
    }
    return new Response("not found", { status: 404 });
  }) as typeof fetch;

  const res = await handleAsrPost(
    new Request("http://localhost:3000/api/kc/speech/asr", {
      method: "POST",
      headers: { "User-Agent": "Mozilla/5.0 Chrome/136" },
      body: makeAudioForm(wav, {
        surface: "blind_exam",
        courseId: "22222222-2222-4222-8222-222222222222",
        durationMs: "4200",
      }),
    }),
    { fetchImpl: mockFetch, apiKey: "test-key", apiBaseUrl: "http://api.local", awaitBackground: true },
  );

  assert.equal(res.status, 200);
  const data = (await res.json()) as { text?: string; duration_ms?: number };
  assert.equal(data.text, "Sea otters keep urchins from eating all the kelp.");
  assert.equal(data.duration_ms, 4200);

  assert.equal(openRouterPayloads.length, 1);
  assert.equal(openRouterPayloads[0].model, "qwen/qwen-audio-3.1-asr-flash");
  assert.equal(openRouterPayloads[0].prompt, "Course: Living Ecosystems.");
  assert.deepEqual(openRouterPayloads[0].provider, { data_collection: "deny", allow_fallbacks: false });
  assert.equal(dbAudioWrites.length, 0);
  assert.equal(usagePayloads.length, 1);
  assert.equal(usagePayloads[0].kind, "asr");
  assert.equal(usagePayloads[0].input_tokens, 240);
  assert.equal(usagePayloads[0].output_tokens, 18);
});
