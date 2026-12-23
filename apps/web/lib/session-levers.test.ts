import assert from "node:assert/strict";
import test from "node:test";

import {
  asOverlay,
  blockChanged,
  childChanged,
  childSettings,
  depthNote,
  lengthNote,
  readChild,
  retryControl,
  settingsBody,
  showCheckIn,
  showDepth,
  showMiss,
  tryNote,
  withoutChild,
  writeBlock,
  writeChild,
  type Overlay,
} from "./session-levers.ts";

const baseline = {
  response_length: "balanced",
  challenge_appetite: "steady",
  explanation_style: "concrete_examples",
  communication_tone: "warm_and_encouraging",
};

test("block levers appear only on the steps that have them", () => {
  assert.equal(showDepth("topic_goal"), true);
  assert.equal(showDepth("case_study"), true);
  assert.equal(showDepth("explanation"), true);
  assert.equal(showDepth("mcq"), false);
  assert.equal(showDepth("curiosity"), false);
  assert.equal(showDepth(""), false);
  assert.equal(showDepth("explanation"), true);

  assert.equal(showMiss("topic_goal"), true);
  assert.equal(showMiss("explanation"), false);
  assert.equal(showMiss("curiosity"), false);

  assert.equal(showCheckIn("explanation"), true);
  assert.equal(showCheckIn("topic_goal"), false);

  assert.deepEqual(retryControl("topic_goal", false), {
    field: "max_retries_before_reveal",
    min: 1,
    max: 5,
    locked: false,
  });
  assert.deepEqual(retryControl("mcq", false), {
    field: "max_retry_attempts",
    min: 1,
    max: 4,
    locked: false,
  });
  assert.equal(retryControl("explanation", false), null);
  assert.equal(retryControl("curiosity", false), null);
  assert.deepEqual(retryControl("topic_goal", true), {
    field: "max_retries_before_reveal",
    min: 1,
    max: 1,
    locked: true,
  });
});

test("a lever is stored only when it differs, and the selected chip stays selected", () => {
  const longer = writeChild({}, baseline.response_length, "response_length", "detailed");
  assert.equal(readChild(longer, baseline.response_length, "response_length"), "detailed");
  assert.equal(childChanged(longer, baseline.response_length, "response_length"), true);

  const back = writeChild(longer, baseline.response_length, "response_length", "balanced");
  assert.deepEqual(back, {});
  assert.equal(childChanged(back, baseline.response_length, "response_length"), false);

  const examples = writeChild({}, baseline.explanation_style, "explanation_style", "concrete_examples");
  assert.deepEqual(examples, {});
  const again = writeChild(
    { child: { explanation_style: "step_by_step" } },
    baseline.explanation_style,
    "explanation_style",
    "step_by_step",
  );
  assert.equal(again.child?.explanation_style, "step_by_step");
});

test("saving the four child fields drops them from the session overlay", () => {
  const overlay: Overlay = {
    child: { response_length: "detailed", communication_tone: "calm_and_gentle" },
    overarching: { encouragement_style: "minimal" },
  };
  const saved = childSettings(overlay, baseline);
  assert.equal(saved.response_length, "detailed");
  assert.equal(saved.challenge_appetite, "steady");
  assert.deepEqual(Object.keys(settingsBody(saved).child_profile).sort(), [
    "challenge_appetite",
    "communication_tone",
    "explanation_style",
    "response_length",
  ]);
  assert.deepEqual(withoutChild(overlay), { overarching: { encouragement_style: "minimal" } });
});

test("depth and tries use the block that is open", () => {
  const config = { blocks: { topic_goal: { explanation_depth: 3, max_retries_before_reveal: 3 } } };
  const deeper = writeBlock({}, config, "topic_goal", "explanation_depth", 5);
  assert.equal(blockChanged(deeper, config, "topic_goal", "explanation_depth"), true);
  assert.equal(writeBlock(deeper, config, "topic_goal", "explanation_depth", 3).blocks, undefined);
  assert.match(depthNote("explanation", 4), /explanatory walkthrough/);
  assert.match(lengthNote("explanation", true), /depth is 3 or more/);
  assert.match(lengthNote("topic_goal", true), /Longer is a fuller reply/);
  assert.match(tryNote(1, 5, false), /1 to 5/);
  assert.match(tryNote(1, 1, true), /keeps this at 1/);
  assert.deepEqual(asOverlay({ child: { response_length: "detailed" }, extra: true }), {
    child: { response_length: "detailed" },
  });
});
