import assert from "node:assert/strict";
import test from "node:test";

import {
  isSoundMuted,
  playCelebration,
  playCompanionChirp,
  playCorrect,
  playRetry,
  playTap,
  setSoundMuted,
  toggleSoundMuted,
} from "./learn-sound.ts";

test("learn-sound: defaults unmuted, toggles cleanly, and never throws in Node/SSR", () => {
  setSoundMuted(false);
  assert.equal(isSoundMuted(), false);
  assert.equal(toggleSoundMuted(), true);
  assert.equal(isSoundMuted(), true);
  assert.equal(toggleSoundMuted(), false);
  assert.equal(isSoundMuted(), false);

  // All audio synthesis calls must safely no-op outside browser AudioContext.
  assert.doesNotThrow(() => {
    playTap();
    playCorrect();
    playRetry();
    playCelebration();
    playCompanionChirp();
  });
});
