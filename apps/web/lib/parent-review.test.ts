import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

import {
  ACTIVITY_CAP,
  LESSON_TYPES,
  activityText,
  blankActivity,
  childLines,
  lessonTypeName,
  moveItem,
  reviewChecks,
  withActivityText,
} from "./parent-review.ts";

test("the five lesson types use plain words", () => {
  assert.deepEqual(
    LESSON_TYPES.map((item) => item.label),
    ["How-to skill", "How something works", "Reading a text", "Facts and words", "Weighing ideas"],
  );
  assert.equal(lessonTypeName("procedural_conceptual"), "How-to skill");
  assert.equal(lessonTypeName("causal_systems"), "How something works");
  assert.equal(lessonTypeName("textual_interpretive"), "Reading a text");
  assert.equal(lessonTypeName("factual_terminological"), "Facts and words");
  assert.equal(lessonTypeName("normative_synthesis"), "Weighing ideas");
  assert.equal(ACTIVITY_CAP, 8);
});

test("course checks are named in plain words", () => {
  const lines = reviewChecks([
    { name: "gaps", result: "ok", note: "" },
    { name: "overlap", result: "fixed", note: "Two lessons said the same thing." },
    { name: "jumps", result: "issue", note: "The third lesson is much harder." },
  ]);
  assert.equal(lines[0]?.sentence, "Missing ideas: Looks good.");
  assert.equal(lines[1]?.sentence, "Repeated ideas: Fixed. Two lessons said the same thing.");
  assert.equal(lines[2]?.sentence, "A jump that is too big: Needs a look. The third lesson is much harder.");
  assert.equal(lines[3]?.sentence, "A finishing lesson: Not checked yet.");
  assert.equal(lines[4]?.sentence, "What the child will be able to do: Not checked yet.");
  assert.equal(lines[5]?.sentence, "Reading level: Not checked yet.");
});

test("a child's preview leaves out the answer key", () => {
  const lines = childLines("mcq", {
    question_stem: "Which is true?",
    choices: [
      { id: "a", text: "The river is blue.", is_correct: true },
      { id: "b", text: "The river is red.", is_correct: false },
    ],
    correct_explanation: "The river is blue.",
  });
  assert.deepEqual(lines, ["Which is true?", "The river is blue.", "The river is red."]);
  assert.equal(lines.join(" ").includes("is_correct"), false);
  const worked = childLines("worked_example", {
    problem_statement: "Add the angles.",
    steps: [{ step_text: "Name the idea.", rationale: "Hidden rationale." }],
    solo_problem: "Try a new triangle.",
    solo_expected_answer: "180 degrees.",
  });
  assert.deepEqual(worked, ["Add the angles.", "Name the idea.", "Try a new triangle."]);
  assert.equal(worked.join(" ").includes("180"), false);
});

test("hand edits move an activity and keep its words", () => {
  const moved = moveItem(["a", "b", "c"], 2, -1);
  assert.deepEqual(moved, ["a", "c", "b"]);
  const data = withActivityText("mcq", { question_stem: "Old" }, "Which is true?");
  assert.equal(activityText("mcq", data), "Which is true?");
  const added = blankActivity("explanation", "blk_new");
  assert.equal(activityText("explanation", added.data), "New activity.");
});

test("the review page shows the type, the edits, and a read-only preview", () => {
  const text = readFileSync(new URL("../components/parent/builder/ParentReview.tsx", import.meta.url), "utf8");
  assert.match(text, /LESSON_TYPES/);
  assert.match(text, /As a child sees it/);
  assert.match(text, /lesson-type/);
  assert.match(text, /action: "lesson"/);
  assert.match(text, /activities/);
  assert.doesNotMatch(text, /from "ai"|@ai-sdk|stage: "blueprint"/);
});

test("the parent review edits component outcomes and depth lines", () => {
  const review = readFileSync(new URL("../components/parent/builder/ParentReview.tsx", import.meta.url), "utf8");
  const editor = readFileSync(new URL("../components/parent/builder/ParentGoalsReview.tsx", import.meta.url), "utf8");
  const build = readFileSync(new URL("../components/parent/builder/ParentBuild.tsx", import.meta.url), "utf8");
  assert.match(review, /ParentGoalsReview/);
  assert.match(editor, /Finish depth/);
  assert.match(editor, /Basic/);
  assert.match(editor, /Deeper/);
  assert.match(editor, /Expert/);
  assert.match(editor, /Key items/);
  assert.match(editor, /Add an outcome/);
  assert.match(editor, /As a child sees it/);
  assert.match(editor, /Key success/);
  assert.match(editor, /\/goals/);
  assert.doesNotMatch(editor, /Course outcomes/);
  assert.doesNotMatch(editor, /Recall/);
  assert.doesNotMatch(editor, /Child text/);
  assert.doesNotMatch(editor, /Statement/);
  assert.doesNotMatch(editor, /Fixed check/);
  assert.match(build, /Lesson goals/);
  assert.doesNotMatch(build, /Lesson activities/);
});
