import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

import { HARNESS_BUTTONS, availableActions } from "./harness-actions.ts";
import { MOVE_ON_LABEL, TELL_ME_MORE_LABEL } from "./kc-goal-start.ts";

test("harness buttons are the labels the lesson sends", () => {
  const lesson = readFileSync(new URL("../components/learn/KcLesson.tsx", import.meta.url), "utf8");
  for (const label of HARNESS_BUTTONS) {
    assert.equal(lesson.includes(label), true, label);
  }
  assert.equal(HARNESS_BUTTONS.includes(TELL_ME_MORE_LABEL), true);
  assert.equal(HARNESS_BUTTONS.includes(MOVE_ON_LABEL), true);
  assert.ok(lesson.indexOf("Tell me more") < lesson.indexOf("Got it - move on"));
});

test("a choice card hides typing, and an explanation offers its buttons", () => {
  const choosing = availableActions({
    status: "in_progress",
    needs_speech: false,
    active_block_type: "mcq",
    active_substep: "ask",
    choice: {
      prompt: "Which way?",
      choices: [
        { id: "a", text: "Up" },
        { id: "b", text: "Down" },
      ],
    },
  });
  assert.equal(choosing.canType, false);
  assert.equal(choosing.choices.length, 2);
  const explaining = availableActions({
    status: "in_progress",
    needs_speech: false,
    active_block_type: "explanation",
    active_substep: "explain",
    choice: null,
  });
  assert.deepEqual(explaining.buttons, ["Tell me more", "Got it - move on"]);
  assert.equal(explaining.canType, true);
  const summary = availableActions({
    status: "in_progress",
    needs_speech: false,
    active_block_type: "explanation",
    active_substep: "summary_check",
    choice: null,
  });
  assert.deepEqual(summary.buttons, ["No final questions — let's continue!"]);
});

test("a goals lesson offers the open check, reply buttons, and Finish topic", () => {
  const checking = availableActions({
    status: "in_progress",
    needs_speech: false,
    recipe: "item_walk",
    items: {
      finish_depth: "deeper",
      goals: [{ id: "g1", text: "Name the four parts.", priority: "core", status: "working", evidence: [], child_view: "" }],
      core_shown: 0,
      core_total: 1,
      open_check: { id: "chk_1", question: "What is the bell?", options: ["Food", "The bell", "Watering"], item_ids: ["g1"] },
      buttons: [],
      ready_to_close: false,
    },
  });
  assert.equal(checking.canType, false);
  assert.deepEqual(checking.choices.map((choice) => choice.text), ["Food", "The bell", "Watering"]);
  const ready = availableActions({
    status: "in_progress",
    needs_speech: false,
    recipe: "item_walk",
    items: {
      finish_depth: "basic",
      goals: [{
        id: "g1", text: "Name the four parts.", priority: "core", status: "shown",
        depth_shown: "basic", evidence: [], child_view: "",
      }],
      core_shown: 1,
      core_total: 1,
      buttons: [{ id: "b1", label: "Quiz me", intent: "check", item_id: "g1" }],
      ready_to_close: true,
    },
  });
  assert.equal(ready.canType, true);
  assert.equal(ready.buttons.includes("Finish topic"), true);
  assert.equal(ready.buttons.includes("Quiz me"), true);
  assert.equal(ready.buttons.includes("I'm stuck"), true);
});
