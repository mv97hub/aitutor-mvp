import assert from "node:assert/strict";
import test from "node:test";

import {
  asOverlay,
  childChanged,
  childSettings,
  depthChanged,
  depthNote,
  lengthNote,
  readChild,
  settingsBody,
  showCheckIn,
  showDepth,
  showMiss,
  withoutChild,
  writeChild,
  writeDepth,
  type Overlay,
} from "./session-levers.ts";

const baseline = {
  response_length: "balanced",
  challenge_appetite: "steady",
  explanation_style: "concrete_examples",
  communication_tone: "warm_and_encouraging",
};

test("goals lesson levers stay available on the open lesson", () => {
  assert.equal(showDepth("topic_goal"), true);
  assert.equal(showDepth(""), true);
  assert.equal(showMiss("explanation"), true);
  assert.equal(showCheckIn("explanation"), true);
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

test("depth and tries use the overarching goals settings", () => {
  const config = { overarching: { explanation_depth: 3 } };
  const deeper = writeDepth({}, config, 5);
  assert.equal(depthChanged(deeper, config), true);
  assert.equal(writeDepth(deeper, config, 3).overarching, undefined);
  assert.match(depthNote("explanation", 4), /Explanation depth, 4 of 5/);
  assert.match(lengthNote("explanation", true), /Longer is a fuller reply/);
  assert.match(lengthNote("topic_goal", true), /Longer is a fuller reply/);
  assert.deepEqual(asOverlay({ child: { response_length: "detailed" }, extra: true }), {
    child: { response_length: "detailed" },
  });
});
