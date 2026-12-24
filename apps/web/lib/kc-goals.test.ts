import assert from "node:assert/strict";
import test from "node:test";

import {
  emptyGoal,
  finishDepthFromAudience,
  moveItem,
  nextGoalId,
  specForSave,
  specFromComponent,
} from "./kc-goals.ts";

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
  assert.equal(goal.basic, "");
  assert.equal(goal.deeper, "");
  assert.equal(goal.expert, "");
});

test("move up and down swap neighbours and leave the ends alone", () => {
  assert.deepEqual(moveItem(["a", "b", "c"], 1, -1), ["b", "a", "c"]);
  assert.deepEqual(moveItem(["a", "b", "c"], 1, 1), ["a", "c", "b"]);
  assert.deepEqual(moveItem(["a", "b"], 0, -1), ["a", "b"]);
  assert.deepEqual(moveItem(["a", "b"], 1, 1), ["a", "b"]);
});

test("finish depth starts from the course audience", () => {
  assert.equal(finishDepthFromAudience("6-8"), "basic");
  assert.equal(finishDepthFromAudience("9-11"), "basic");
  assert.equal(finishDepthFromAudience("12-14"), "deeper");
  assert.equal(finishDepthFromAudience("15-17"), "deeper");
  assert.equal(finishDepthFromAudience("18+"), "deeper");
  assert.equal(finishDepthFromAudience("adult"), "deeper");
  assert.equal(finishDepthFromAudience("university"), "expert");
});

test("the editor reads version 2 outcomes and a version 1 child sentence", () => {
  const version2 = specFromComponent({
    version: 2,
    big_question: "How can a sound make a dog's mouth water?",
    outcomes: [{ id: "g1", text: "Name the four parts.", target_level: 1, priority: "core", success: { line: "Named.", checks: ["Named."] } }],
    key_items: ["Bell", "Food", "Pairing"],
  }, "12-14");
  assert.equal(version2.outcomes[0]?.text, "Name the four parts.");
  assert.equal(version2.outcomes[0]?.basic, "Named.");
  assert.equal(version2.finish_depth, "deeper");
  assert.deepEqual(
    version2.key_items.map((item) => item.text),
    ["Bell", "Food", "Pairing"],
  );
  const objects = specFromComponent({
    version: 2,
    finish_depth: "expert",
    key_items: [
      { text: "Bell", basic: "A bell can be a signal.", deeper: "The bell is paired with food.", expert: "The bell predicts food only after pairing." },
      { text: "Food", basic: "Food makes the dog drool.", deeper: "", expert: "" },
    ],
    outcomes: [
      {
        id: "g1",
        text: "Name the four parts.",
        target_level: 1,
        priority: "core",
        success: { line: "Named.", checks: ["Named."] },
        basic: "The four parts are named.",
        deeper: "Each part is matched to the example.",
        expert: "A near-miss example is told apart.",
      },
    ],
  });
  assert.equal(objects.finish_depth, "expert");
  assert.equal(objects.key_items[0]?.basic, "A bell can be a signal.");
  assert.equal(objects.outcomes[0]?.expert, "A near-miss example is told apart.");
  const version1 = specFromComponent({
    version: 1,
    items: [{ id: "g1", child_text: "Name the four parts.", statement: "Identify the parts.", target_level: 1 }],
  });
  assert.equal(version1.outcomes[0]?.text, "Name the four parts.");
  const saved = specForSave(objects);
  assert.equal(saved.version, 2);
  assert.equal(saved.finish_depth, "expert");
  assert.equal("items" in saved, false);
  assert.equal("fixed_check" in saved, false);
  const savedKeys = saved.key_items as { text: string; basic: string }[];
  assert.equal(savedKeys[0]?.text, "Bell");
  assert.equal(savedKeys[0]?.basic, "A bell can be a signal.");
  const savedOutcomes = saved.outcomes as { basic: string; deeper: string; expert: string }[];
  assert.equal(savedOutcomes[0]?.deeper, "Each part is matched to the example.");
});
