import assert from "node:assert/strict";
import test from "node:test";

import { TutorAudioManager, nextSpeechSpeed } from "./audio-manager.ts";
import { setSoundMuted } from "./learn-sound.ts";

test("TutorAudioManager suppresses auto-play when muted, plays explicit taps, and supports instant barge-in stop", async () => {
  assert.equal(nextSpeechSpeed(0.85), 1.0);
  assert.equal(nextSpeechSpeed(1.0), 1.15);
  assert.equal(nextSpeechSpeed(1.15), 0.85);

  const originalFetch = globalThis.fetch;
  const originalAudio = (globalThis as { Audio?: unknown }).Audio;
  const originalCreate = URL.createObjectURL;
  const originalRevoke = URL.revokeObjectURL;

  let fetchCount = 0;
  const createdAudios: Array<{ paused: boolean; play: () => Promise<void>; pause: () => void }> = [];

  class FakeAudio {
    paused = true;
    currentTime = 0;
    src = "";
    private handlers: Record<string, Array<() => void>> = {};
    constructor(url: string) {
      this.src = url;
      createdAudios.push(this);
    }
    addEventListener(type: string, fn: () => void) {
      (this.handlers[type] ||= []).push(fn);
    }
    async play() {
      this.paused = false;
    }
    pause() {
      this.paused = true;
    }
  }

  globalThis.fetch = (async () => {
    fetchCount += 1;
    return new Response(new Uint8Array([0x49, 0x44, 0x33, 0x03]), {
      status: 200,
      headers: { "Content-Type": "audio/mpeg" },
    });
  }) as typeof fetch;
  (globalThis as { Audio?: unknown }).Audio = FakeAudio;
  URL.createObjectURL = () => "blob:fake-audio-1";
  URL.revokeObjectURL = () => {};

  try {
    const mgr = new TutorAudioManager();

    // 1. Muted suppresses automatic playback
    setSoundMuted(true);
    const autoResult = await mgr.play({ id: "m1", text: "Hello learner", explicitUserIntent: false });
    assert.equal(autoResult, false);
    assert.equal(fetchCount, 0);

    // 2. Explicit user tap plays even when chimes are muted
    const tapResult = await mgr.play({ id: "m1", text: "Hello learner", explicitUserIntent: true });
    assert.equal(tapResult, true);
    assert.equal(fetchCount, 1);
    assert.equal(mgr.getSnapshot().status, "playing");
    assert.equal(createdAudios[0].paused, false);

    // 3. Instant barge-in stop() immediately pauses audio and resets status
    mgr.stop();
    assert.equal(createdAudios[0].paused, true);
    assert.equal(mgr.getSnapshot().status, "idle");
    assert.equal(mgr.getSnapshot().activeId, null);

    // 4. Outage returns calm toast (no browser speechSynthesis)
    setSoundMuted(false);
    globalThis.fetch = (async () =>
      Response.json({ detail: "Voice playback is temporarily resting — keep reading below!", code: "TTS_UNAVAILABLE" }, { status: 503 })) as typeof fetch;
    const failed = await mgr.play({ id: "m2", text: "Outage line", explicitUserIntent: true });
    assert.equal(failed, false);
    assert.match(String(mgr.getSnapshot().toast), /temporarily resting/i);
  } finally {
    setSoundMuted(false);
    globalThis.fetch = originalFetch;
    (globalThis as { Audio?: unknown }).Audio = originalAudio;
    URL.createObjectURL = originalCreate;
    URL.revokeObjectURL = originalRevoke;
  }
});
