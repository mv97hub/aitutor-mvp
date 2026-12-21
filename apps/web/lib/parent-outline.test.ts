import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

import {
  nextLessonTitle,
  normalizeOutlineBlueprint,
  outlineLessonCount,
  outlineProgressLabel,
  outlineRetryNote,
  outlineWaitNote,
  parentOutlineProblem,
} from "./parent-outline.ts";

test("the outline counter never moves backwards", () => {
  assert.equal(outlineProgressLabel(0), "Planning the lessons…");
  assert.equal(outlineProgressLabel(1), "1 lesson planned so far");
  assert.equal(outlineProgressLabel(7), "7 lessons planned so far");
  assert.equal(outlineLessonCount(0, 7), 7);
  assert.equal(outlineLessonCount(7, 3), 7);
  assert.equal(outlineLessonCount(7, 8), 8);
  assert.match(outlineWaitNote(), /can take a minute/);
  assert.match(outlineRetryNote("busy"), /busy/);
  assert.match(outlineRetryNote("reply"), /Trying again/);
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
  assert.match(text, /Loading the outline/);
  assert.match(text, /outlineWaitNote/);
  assert.match(text, /parent-outline-wait/);
  assert.match(text, /Each lesson gets its own outcomes/);
  assert.match(text, /Finish at/);
  assert.match(text, /Key items/);
  const ask = text.indexOf("Ask for a change");
  const plan = text.indexOf("parent-outline-plan");
  assert.ok(ask !== -1 && plan !== -1 && ask < plan);
});

test("a goals blueprint still shows lessons when course outcomes are missing", () => {
  const missing = normalizeOutlineBlueprint({
    units: [
      {
        title: "Origins",
        summary: "",
        components: [{ code: "poland", title: "The invasion of Poland", summary: "How the war began." }],
      },
    ],
  });
  assert.deepEqual(missing?.outcomes, []);
  assert.equal(missing?.units[0]?.components[0]?.title, "The invasion of Poland");
  const objects = normalizeOutlineBlueprint({
    outcomes: [{ text: "Name the four parts." }],
    units: [{ title: "One", components: [{ title: "Lesson" }] }],
  });
  assert.deepEqual(objects?.outcomes, ["Name the four parts."]);
  assert.equal(normalizeOutlineBlueprint({ outcomes: [], units: [] }), null);
});
