import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

import {
  ITEM_VOICE_CACHE_SCOPE,
  SURENESS_SPEECH,
  handsFreeLessonSpeech,
  numberedChoiceSpeech,
  quickCheckSpeech,
  replyButtonLabel,
  replyButtonsSpeech,
} from "./item-voice.ts";
import { spokenChoiceIndex } from "./spoken-choice.ts";

const webRoot = join(dirname(fileURLToPath(import.meta.url)), "..");

test("spoken choice matches numbers, ordinals, and labels", () => {
  const labels = ["Tell me more", "Show an example", "Quiz me"];
  assert.equal(spokenChoiceIndex("one", labels), 0);
  assert.equal(spokenChoiceIndex("Two!", labels), 1);
  assert.equal(spokenChoiceIndex("THREE", labels), 2);
  assert.equal(spokenChoiceIndex("four", labels), null);
  assert.equal(spokenChoiceIndex("first", labels), 0);
  assert.equal(spokenChoiceIndex("second", labels), 1);
  assert.equal(spokenChoiceIndex("the third", labels), null);
  assert.equal(spokenChoiceIndex("third", labels), 2);
  assert.equal(spokenChoiceIndex("2", labels), 1);
  assert.equal(spokenChoiceIndex("quiz me", labels), 2);
  assert.equal(spokenChoiceIndex("Quiz me.", labels), 2);
  assert.equal(spokenChoiceIndex("Show an example", labels), 1);
  assert.equal(spokenChoiceIndex("I think the bell is the conditioned stimulus", labels), null);
  assert.equal(spokenChoiceIndex("", labels), null);
  assert.equal(spokenChoiceIndex("pretty sure", ["Guessing", "Pretty sure", "Certain"]), 1);
  assert.equal(spokenChoiceIndex("Certain!", ["Guessing", "Pretty sure", "Certain"]), 2);
});

test("hands-free speech reads the reply, then numbered buttons or a quick check", () => {
  assert.equal(replyButtonLabel({ intent: "wonder", label: "I wonder" }), "I have a question");
  assert.equal(replyButtonLabel({ intent: "wonder", label: "I'm curious" }), "I'm curious");
  assert.equal(numberedChoiceSpeech(["Tell me more", "Quiz me"]), "One, Tell me more. Two, Quiz me");
  assert.equal(
    replyButtonsSpeech([
      { id: "b1", label: "Tell me more", intent: "again", item_id: "" },
      { id: "b2", label: "Quiz me", intent: "check", item_id: "g1" },
    ]),
    "You can say: One, Tell me more. Two, Quiz me.",
  );
  assert.equal(
    quickCheckSpeech("After training, what is the bell?", ["The conditioned stimulus", "Food"]),
    "After training, what is the bell? One, The conditioned stimulus. Two, Food.",
  );
  assert.equal(SURENESS_SPEECH, "How sure are you? Guessing, pretty sure, or certain.");
  assert.equal(
    handsFreeLessonSpeech({
      reply: "A bell can start to mean food.",
      buttons: [{ id: "b1", label: "Quiz me", intent: "check", item_id: "g1" }],
    }),
    "A bell can start to mean food. You can say: One, Quiz me.",
  );
  assert.equal(
    handsFreeLessonSpeech({
      reply: "Here is a quick check.",
      buttons: [{ id: "b1", label: "Quiz me", intent: "check", item_id: "g1" }],
      openCheck: { question: "What is the bell?", options: ["A signal", "Food"] },
    }),
    "Here is a quick check. What is the bell? One, A signal. Two, Food.",
  );
  assert.equal(ITEM_VOICE_CACHE_SCOPE, "ephemeral_turn");
});

test("goals lesson speech never uses the shared audio cache", () => {
  const files = [
    "components/learn/items/ItemLesson.tsx",
    "components/learn/items/QuickCheckCard.tsx",
    "lib/item-voice.ts",
    "lib/spoken-choice.ts",
  ];
  for (const rel of files) {
    const text = readFileSync(join(webRoot, rel), "utf8");
    assert.equal(text.includes("shared_static"), false, rel);
  }
  const folder = join(webRoot, "components/learn/items");
  for (const name of readdirSync(folder)) {
    const text = readFileSync(join(folder, name), "utf8");
    assert.equal(text.includes("shared_static"), false, name);
    assert.equal(text.includes("tts-cache"), false, name);
  }
  const lesson = readFileSync(join(webRoot, "components/learn/items/ItemLesson.tsx"), "utf8");
  assert.match(lesson, /ITEM_VOICE_CACHE_SCOPE/);
  assert.match(lesson, /spokenChoiceIndex/);
  assert.match(lesson, /VoiceComposerControls/);
  assert.match(lesson, /ListenButton/);
  const policy = readFileSync(join(webRoot, "../api/app/speech_policy.py"), "utf8");
  assert.match(policy, /NEVER imports `blind_evaluator` or the tutor prompt and loop modules/);
});
