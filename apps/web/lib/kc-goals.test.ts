import assert from "node:assert/strict";
import test from "node:test";

import { emptyGoal, moveItem, nextGoalId, specForSave, specFromComponent } from "./kc-goals.ts";

test("next goal id follows the highest g number", () => {
  assert.equal(nextGoalId([]), "g1");
  assert.equal(nextGoalId([{ id: "g1" }, { id: "g3" }]), "g4");
});

test("a new outcome starts empty and must-have", () => {
  const goal = emptyGoal("g2");
  assert.equal(goal.id, "g2");
  assert.equal(goal.priority, "core");
  assert.equal(goal.text, "");
  assert.equal(goal.target_level, 2);
  assert.deepEqual(goal.success.checks, [""]);
});

test("move up and down swap neighbours and leave the ends alone", () => {
  assert.deepEqual(moveItem(["a", "b", "c"], 1, -1), ["b", "a", "c"]);
  assert.deepEqual(moveItem(["a", "b", "c"], 1, 1), ["a", "c", "b"]);
  assert.deepEqual(moveItem(["a", "b"], 0, -1), ["a", "b"]);
  assert.deepEqual(moveItem(["a", "b"], 1, 1), ["a", "b"]);
});

test("the editor reads version 2 outcomes and a version 1 child sentence", () => {
  const version2 = specFromComponent({
    version: 2,
    big_question: "How can a sound make a dog's mouth water?",
    outcomes: [{ id: "g1", text: "Name the four parts.", target_level: 1, priority: "core", success: { line: "Named.", checks: ["Named."] } }],
    key_items: ["Bell", "Food", "Pairing"],
  });
  assert.equal(version2.outcomes[0]?.text, "Name the four parts.");
  assert.deepEqual(version2.key_items, ["Bell", "Food", "Pairing"]);
  const objects = specFromComponent({
    version: 2,
    key_items: [
      { text: "Bell", basic: "", deeper: "", expert: "" },
      { text: "Food", basic: "", deeper: "", expert: "" },
    ],
  });
  assert.deepEqual(objects.key_items, ["Bell", "Food"]);
  const version1 = specFromComponent({
    version: 1,
    items: [{ id: "g1", child_text: "Name the four parts.", statement: "Identify the parts.", target_level: 1 }],
  });
  assert.equal(version1.outcomes[0]?.text, "Name the four parts.");
  const saved = specForSave(version2);
  assert.equal(saved.version, 2);
  assert.equal("items" in saved, false);
  assert.equal("fixed_check" in saved, false);
});
