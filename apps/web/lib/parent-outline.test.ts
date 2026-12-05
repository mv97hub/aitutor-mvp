import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

import { nextLessonTitle, outlineLessonCount, outlineProgressLabel, parentOutlineProblem } from "./parent-outline.ts";

test("the outline counter never moves backwards", () => {
  assert.equal(outlineProgressLabel(0), "Planning the lessons…");
  assert.equal(outlineProgressLabel(1), "1 lesson planned so far");
  assert.equal(outlineProgressLabel(7), "7 lessons planned so far");
  assert.equal(outlineLessonCount(0, 7), 7);
  assert.equal(outlineLessonCount(7, 3), 7);
  assert.equal(outlineLessonCount(7, 8), 8);
});

test("a new lesson gets its own name and a rejected save stays in parent words", () => {
  assert.equal(nextLessonTitle(["The spring"]), "New lesson");
  assert.equal(nextLessonTitle(["New lesson", "The sea"]), "New lesson 2");
  assert.equal(parentOutlineProblem("Return at least two components."), "A course keeps at least two lessons.");
  assert.equal(
    parentOutlineProblem("Two components are titled 'New lesson'. Titles are distinct."),
    "Two lessons have the same name. Give each lesson its own name.",
  );
});

test("the outline page applies a chat change only when the parent asks", () => {
  const text = readFileSync(new URL("../components/parent/builder/ParentOutline.tsx", import.meta.url), "utf8");
  assert.match(text, /outline_only: true/);
  assert.match(text, /Apply/);
  assert.match(text, /Decline/);
  assert.doesNotMatch(text, /@ai-sdk|from "ai"/);
  assert.doesNotMatch(text, /stage: "unit"|stage: "review"/);
  assert.match(text, /stage: "blueprint"/);
  assert.match(text, /Move up/);
  assert.match(text, /Move down/);
  const ask = text.indexOf("Ask for a change");
  const plan = text.indexOf(">By the end<");
  assert.ok(ask !== -1 && plan !== -1 && ask < plan);
});
