import assert from "node:assert/strict";
import test from "node:test";

import { canAddOutcome, canRemoveOutcome, emptyGoal, moveItem, nextGoalId } from "./kc-goals.ts";

test("next goal id follows the highest g number", () => {
  assert.equal(nextGoalId([]), "g1");
  assert.equal(nextGoalId([{ id: "g1" }, { id: "g3" }]), "g4");
});

test("a new goal starts empty and must-have", () => {
  const goal = emptyGoal("g2");
  assert.equal(goal.id, "g2");
  assert.equal(goal.priority, "core");
  assert.equal(goal.statement, "");
  assert.deepEqual(goal.success.checks, [""]);
});

test("move up and down swap neighbours and leave the ends alone", () => {
  assert.deepEqual(moveItem(["a", "b", "c"], 1, -1), ["b", "a", "c"]);
  assert.deepEqual(moveItem(["a", "b", "c"], 1, 1), ["a", "c", "b"]);
  assert.deepEqual(moveItem(["a", "b"], 0, -1), ["a", "b"]);
  assert.deepEqual(moveItem(["a", "b"], 1, 1), ["a", "b"]);
});

test("outcomes can be removed only while more than three remain, and added up to six", () => {
  assert.equal(canRemoveOutcome(3), false);
  assert.equal(canRemoveOutcome(4), true);
  assert.equal(canAddOutcome(5), true);
  assert.equal(canAddOutcome(6), false);
});
