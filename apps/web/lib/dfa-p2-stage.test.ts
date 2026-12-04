import assert from "node:assert/strict";
import test from "node:test";

import { quizFor } from "./learn-mobile.ts";
import * as learnMod from "./learn.ts";

test("DFA-08: quizFor preserves multi, order, flaw & explain modes instead of hardcoding single/false", () => {
  const flawQuiz = quizFor({
    prompt: "Tap the flawed step and explain why:",
    choices: [
      { id: "line_1", text: "2x + 4 = 10" },
      { id: "line_2", text: "2x = 14" },
    ],
    type: "flaw",
    explain: true,
  } as Parameters<typeof quizFor>[0]);
  assert.equal(flawQuiz.type, "flaw");
  assert.equal(flawQuiz.explain, true);

  const orderQuiz = quizFor({
    prompt: "Put steps in order:",
    choices: [
      { id: "s1", text: "Subtract 4" },
      { id: "s2", text: "Divide by 2" },
    ],
    type: "order",
    explain: false,
  } as Parameters<typeof quizFor>[0]);
  assert.equal(orderQuiz.type, "order");
  assert.equal(orderQuiz.explain, false);
});

test("DFA-09: SplitPassageReader sentence segmentation for Tap-to-Cite & Rung-4 Deep Thinking badge", () => {
  const api = learnMod as Record<string, unknown>;
  assert.equal(typeof api.splitPassageIntoParagraphSentences, "function", "Expected splitPassageIntoParagraphSentences");
  assert.equal(typeof api.rungBadgeForBlock, "function", "Expected rungBadgeForBlock");

  const split = api.splitPassageIntoParagraphSentences as (text: string) => { paragraphNumber: number; sentences: string[] }[];
  const paragraphs = split(
    "Rivers carry fresh water from the hills to the sea. Fish migrate along these currents.\n\nTowns grow beside rivers because boats can move food and people.",
  );
  assert.equal(paragraphs.length, 2);
  assert.equal(paragraphs[0].paragraphNumber, 1);
  assert.deepEqual(paragraphs[0].sentences, [
    "Rivers carry fresh water from the hills to the sea.",
    "Fish migrate along these currents.",
  ]);
  assert.equal(paragraphs[1].sentences[0], "Towns grow beside rivers because boats can move food and people.");

  const rungBadge = api.rungBadgeForBlock as (blockType: string, substep?: string) => { rung: 1 | 2 | 3 | 4; label: string; hardExercise: boolean };
  const tb = rungBadge("teach_back", "initial_explanation");
  assert.equal(tb.rung, 4);
  assert.equal(tb.hardExercise, true);
  assert.match(tb.label, /Deep Thinking · Own Words/);

  const cur = rungBadge("curiosity", "hook_and_predict");
  assert.equal(cur.rung, 1);
  assert.equal(cur.hardExercise, false);
});
