import assert from "node:assert/strict";
import test from "node:test";

import { handleTtsPost } from "./speech-tts-handler.ts";
import { sanitizeTextForSpeech, ttsCacheKey } from "./qwen-voices.ts";
import { isEmbeddedKinderDesktop } from "./speech-capabilities.ts";
import { TtsLruCache } from "./tts-lru-cache.ts";

const FAKE_MP3 = new Uint8Array([0x49, 0x44, 0x33, 0x03, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0xff, 0xfb]);

test("test_electron_user_agent_rejected_403: embedded desktop User-Agent or header fails closed before OpenRouter", async () => {
  assert.equal(isEmbeddedKinderDesktop("Mozilla/5.0 Electron/44.9.1 Chrome/136"), true);
  assert.equal(isEmbeddedKinderDesktop("KinderComputers/1.6.1"), true);
  assert.equal(isEmbeddedKinderDesktop("Mozilla/5.0 (Macintosh; Intel Mac OS X) Safari/605.1.15"), false);

  let fetchCalls = 0;
  const mockFetch = (async () => {
    fetchCalls += 1;
    return new Response(FAKE_MP3, { status: 200 });
  }) as typeof fetch;

  for (const headers of [
    { "Content-Type": "application/json", "User-Agent": "Mozilla/5.0 Electron/44.9.1 Safari/537.36" },
    { "Content-Type": "application/json", "User-Agent": "KinderComputers/1.6.1" },
    { "Content-Type": "application/json", "User-Agent": "Mozilla/5.0 Safari/605.1", "X-Kinder-Embedded": "1" },
  ]) {
    const req = new Request("http://localhost:3000/api/kc/speech/tts", {
      method: "POST",
      headers,
      body: JSON.stringify({ text: "Hello learner!", presetId: "warm_coach", speed: 1.0 }),
    });
    const res = await handleTtsPost(req, {
      fetchImpl: mockFetch,
      apiKey: "test-openrouter-key",
      apiBaseUrl: "http://api.local",
      lru: new TtsLruCache(),
    });
    assert.equal(res.status, 403);
  }
  assert.equal(fetchCalls, 0);
});

test("test_tts_sends_data_collection_deny_and_streams_audio: sanitizes text, calls OpenRouter tts-next with zero-retention & streams mp3", async () => {
  assert.equal(
    sanitizeTextForSpeech("**Great!** `A -> B` means *x >= 3/4*."),
    "Great! A leads to B means x greater than or equal to three fourths.",
  );

  const openRouterBodies: Array<Record<string, unknown>> = [];
  const usageCalls: Array<Record<string, unknown>> = [];
  const mockFetch = (async (input: string | URL | Request, init?: RequestInit) => {
    const url = String(input);
    if (url.includes("/kc/speech/context")) {
      return Response.json({ speech_mode: "two_way", tts_enabled: true, asr_enabled: true, voice_preset: "calm_mentor", tts_speed: 1.0 });
    }
    if (url.includes("/kc/speech/tts-cache/")) {
      return new Response("miss", { status: 404 });
    }
    if (url.includes("/kc/speech/usage")) {
      usageCalls.push(JSON.parse(String(init?.body || "{}")));
      return Response.json({ ok: true });
    }
    if (url === "https://openrouter.ai/api/v1/audio/speech") {
      openRouterBodies.push(JSON.parse(String(init?.body || "{}")));
      return new Response(FAKE_MP3, {
        status: 200,
        headers: { "Content-Type": "audio/mpeg", "x-generation-id": "gen-tts-1" },
      });
    }
    return new Response("not found", { status: 404 });
  }) as typeof fetch;

  const req = new Request("http://localhost:3000/api/kc/speech/tts", {
    method: "POST",
    headers: { "Content-Type": "application/json", "User-Agent": "Mozilla/5.0 Chrome/136" },
    body: JSON.stringify({
      studentId: "11111111-1111-4111-8111-111111111111",
      text: "**Look closely:** `heat -> vapor`!",
      presetId: "calm_mentor",
      speed: 1.0,
      cacheScope: "ephemeral_turn",
    }),
  });

  const res = await handleTtsPost(req, {
    fetchImpl: mockFetch,
    apiKey: "test-openrouter-key",
    apiBaseUrl: "http://api.local",
    lru: new TtsLruCache(),
    awaitBackground: true,
  });

  assert.equal(res.status, 200);
  assert.equal(res.headers.get("Content-Type"), "audio/mpeg");
  assert.equal(res.headers.get("X-TTS-Cache"), "MISS");
  const bytes = new Uint8Array(await res.arrayBuffer());
  assert.deepEqual(bytes, FAKE_MP3);

  assert.equal(openRouterBodies.length, 1);
  assert.equal(openRouterBodies[0].model, "qwen/qwen-audio-3.1-tts-flash");
  assert.equal(openRouterBodies[0].voice, "Luna_v3.1");
  assert.equal(typeof openRouterBodies[0].instructions, "string");
  assert.equal(openRouterBodies[0].response_format, "mp3");
  assert.equal(openRouterBodies[0].stream_format, "audio");
  assert.deepEqual(openRouterBodies[0].provider, { data_collection: "deny", allow_fallbacks: false });
  assert.match(String(openRouterBodies[0].input), /Look closely: heat leads to vapor!/);
  assert.equal(usageCalls.length, 1);
  assert.equal(usageCalls[0].kind, "tts");
});

test("test_tts_shared_static_two_tier_cache_hit: Tier-1 RAM hit and Tier-2 Postgres hit make 0 extra OpenRouter calls", async () => {
  let openRouterCalls = 0;
  const pgStore = new Map<string, Uint8Array>();

  const mockFetch = (async (input: string | URL | Request, init?: RequestInit) => {
    const url = String(input);
    const method = (init?.method || "GET").toUpperCase();
    if (url.includes("/kc/speech/tts-cache/")) {
      const key = url.split("/kc/speech/tts-cache/")[1];
      if (method === "PUT") {
        pgStore.set(key, new Uint8Array(init?.body as ArrayBuffer));
        return Response.json({ stored: true });
      }
      const hit = pgStore.get(key);
      if (hit) {
        return new Response(hit, { status: 200, headers: { "Content-Type": "audio/mpeg", "X-TTS-Cache": "HIT" } });
      }
      return new Response("miss", { status: 404 });
    }
    if (url === "https://openrouter.ai/api/v1/audio/speech") {
      openRouterCalls += 1;
      return new Response(FAKE_MP3, { status: 200, headers: { "Content-Type": "audio/mpeg" } });
    }
    return Response.json({ ok: true });
  }) as typeof fetch;

  const lru = new TtsLruCache();
  const body = JSON.stringify({
    text: "What do you think happens when sea otters disappear?",
    presetId: "warm_coach",
    speed: 1.0,
    cacheScope: "shared_static",
  });

  // 1. First request -> OpenRouter miss, populates Tier-1 RAM and Tier-2 Postgres
  const r1 = await handleTtsPost(
    new Request("http://localhost:3000/api/kc/speech/tts", {
      method: "POST",
      headers: { "Content-Type": "application/json", "User-Agent": "Mozilla/5.0 Chrome/136" },
      body,
    }),
    { fetchImpl: mockFetch, apiKey: "test-key", apiBaseUrl: "http://api.local", lru, awaitBackground: true },
  );
  assert.equal(r1.status, 200);
  await r1.arrayBuffer();
  assert.equal(openRouterCalls, 1);
  assert.equal(pgStore.size, 1);

  // 2. Second request -> Tier-1 RAM hit (0 OpenRouter calls)
  const r2 = await handleTtsPost(
    new Request("http://localhost:3000/api/kc/speech/tts", {
      method: "POST",
      headers: { "Content-Type": "application/json", "User-Agent": "Mozilla/5.0 Chrome/136" },
      body,
    }),
    { fetchImpl: mockFetch, apiKey: "test-key", apiBaseUrl: "http://api.local", lru, awaitBackground: true },
  );
  assert.equal(r2.status, 200);
  assert.equal(r2.headers.get("X-TTS-Cache"), "HIT-RAM");
  assert.deepEqual(new Uint8Array(await r2.arrayBuffer()), FAKE_MP3);
  assert.equal(openRouterCalls, 1);

  // 3. After cold container restart (fresh empty RAM LRU) -> Tier-2 Postgres hit (still 0 extra OpenRouter calls)
  const freshLru = new TtsLruCache();
  const r3 = await handleTtsPost(
    new Request("http://localhost:3000/api/kc/speech/tts", {
      method: "POST",
      headers: { "Content-Type": "application/json", "User-Agent": "Mozilla/5.0 Chrome/136" },
      body,
    }),
    { fetchImpl: mockFetch, apiKey: "test-key", apiBaseUrl: "http://api.local", lru: freshLru, awaitBackground: true },
  );
  assert.equal(r3.status, 200);
  assert.equal(r3.headers.get("X-TTS-Cache"), "HIT-PG");
  assert.deepEqual(new Uint8Array(await r3.arrayBuffer()), FAKE_MP3);
  assert.equal(openRouterCalls, 1);
  assert.equal(
    ttsCacheKey("qwen/qwen-audio-3.1-tts-next", "warm_coach", 1.0, "What do you think happens when sea otters disappear?").length,
    64,
  );
});

test("test_tts_failover_to_fallback_and_clean_503: primary 502 retries once on tts-next; dual failure returns 503 TTS_UNAVAILABLE", async () => {
  const seenModels: string[] = [];
  let fallbackSucceeds = true;

  const mockFetch = (async (input: string | URL | Request, init?: RequestInit) => {
    const url = String(input);
    if (url.includes("/kc/speech/tts-cache/")) return new Response("miss", { status: 404 });
    if (url === "https://openrouter.ai/api/v1/audio/speech") {
      const payload = JSON.parse(String(init?.body || "{}"));
      seenModels.push(String(payload.model));
      if (payload.model === "qwen/qwen-audio-3.1-tts-flash") {
        assert.equal(payload.voice, "Eric_v3.1");
        assert.equal(typeof payload.instructions, "string");
        return new Response("upstream bad gateway", { status: 502 });
      }
      if (payload.model === "qwen/qwen-audio-3.1-tts-next") {
        if (!fallbackSucceeds) return new Response("next down", { status: 503 });
        assert.equal(String(payload.input).includes("[Speaker style:"), true);
        return new Response(FAKE_MP3, { status: 200, headers: { "Content-Type": "audio/mpeg" } });
      }
    }
    return Response.json({ ok: true });
  }) as typeof fetch;

  // 1. Primary 502 -> automatic single fallback to tts-next succeeds
  const r1 = await handleTtsPost(
    new Request("http://localhost:3000/api/kc/speech/tts", {
      method: "POST",
      headers: { "Content-Type": "application/json", "User-Agent": "Mozilla/5.0 Chrome/136" },
      body: JSON.stringify({ text: "Try explaining it in your own words.", presetId: "warm_coach", speed: 1.0 }),
    }),
    { fetchImpl: mockFetch, apiKey: "test-key", apiBaseUrl: "http://api.local", lru: new TtsLruCache(), awaitBackground: true },
  );
  assert.equal(r1.status, 200);
  assert.equal(r1.headers.get("X-TTS-Fallback"), "1");
  assert.deepEqual(seenModels, ["qwen/qwen-audio-3.1-tts-flash", "qwen/qwen-audio-3.1-tts-next"]);

  // 2. Dual failure -> structured 503 TTS_UNAVAILABLE
  fallbackSucceeds = false;
  const r2 = await handleTtsPost(
    new Request("http://localhost:3000/api/kc/speech/tts", {
      method: "POST",
      headers: { "Content-Type": "application/json", "User-Agent": "Mozilla/5.0 Chrome/136" },
      body: JSON.stringify({ text: "Another line when both are down.", presetId: "warm_coach", speed: 1.0 }),
    }),
    { fetchImpl: mockFetch, apiKey: "test-key", apiBaseUrl: "http://api.local", lru: new TtsLruCache(), awaitBackground: true },
  );
  assert.equal(r2.status, 503);
  const errBody = (await r2.json()) as { code?: string; detail?: string };
  assert.equal(errBody.code, "TTS_UNAVAILABLE");
  assert.match(String(errBody.detail), /temporarily resting/i);
});

test("test_tts_rejected_403_when_parent_sets_speech_mode_off: honors parent off lock before OpenRouter", async () => {
  let openRouterCalls = 0;
  const mockFetch = (async (input: string | URL | Request) => {
    const url = String(input);
    if (url.includes("/kc/speech/context")) {
      return Response.json({ speech_mode: "off", tts_enabled: false, asr_enabled: false });
    }
    if (url === "https://openrouter.ai/api/v1/audio/speech") {
      openRouterCalls += 1;
      return new Response(FAKE_MP3, { status: 200 });
    }
    return new Response("not found", { status: 404 });
  }) as typeof fetch;

  const res = await handleTtsPost(
    new Request("http://localhost:3000/api/kc/speech/tts", {
      method: "POST",
      headers: { "Content-Type": "application/json", "User-Agent": "Mozilla/5.0 Chrome/136" },
      body: JSON.stringify({
        studentId: "11111111-1111-4111-8111-111111111111",
        text: "Should be blocked",
      }),
    }),
    { fetchImpl: mockFetch, apiKey: "test-key", apiBaseUrl: "http://api.local", lru: new TtsLruCache() },
  );
  assert.equal(res.status, 403);
  assert.equal(openRouterCalls, 0);
});
