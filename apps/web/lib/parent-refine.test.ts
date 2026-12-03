import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

import { REFINE_SHORTCUTS, tickedLessons } from "./parent-refine.ts";

test("the three refine shortcuts say what they change", () => {
  assert.deepEqual(
    REFINE_SHORTCUTS.map((item) => item.label),
    ["Add a quiz at the end", "Make it shorter", "Make it easier"],
  );
  assert.match(REFINE_SHORTCUTS[0].text, /three multiple choice questions/);
  assert.match(REFINE_SHORTCUTS[1].text, /at least one activity that teaches it/);
  assert.match(REFINE_SHORTCUTS[2].text, /simpler words/);
});

test("an unticked lesson is left out", () => {
  const chosen = tickedLessons([{ id: "river" }, { id: "sea" }], { sea: false });
  assert.deepEqual(
    chosen.map((item) => item.id),
    ["river"],
  );
});

test("the review page can propose, decline, apply, and undo", () => {
  const text = readFileSync(new URL("../components/parent/builder/ParentReview.tsx", import.meta.url), "utf8");
  assert.match(text, /REFINE_SHORTCUTS/);
  assert.match(text, /Show what would change/);
  assert.match(text, /This lesson/);
  assert.match(text, /Every lesson/);
  assert.match(text, /Decline/);
  assert.match(text, /Undo/);
  assert.match(text, /action: "refine"/);
  assert.doesNotMatch(text, /from "ai"|@ai-sdk/);
});
