import assert from "node:assert/strict";
import test from "node:test";

import { anotherModel, writeLessons } from "./parent-activities.ts";

test("one failed lesson does not stop the others", async () => {
  const started: string[] = [];
  const result = await writeLessons(["a", "b", "c"], async (job) => {
    started.push(job);
    if (job === "b") throw new Error("b failed");
  });
  assert.deepEqual(started, ["a", "b", "c"]);
  assert.deepEqual([...result.done].sort(), ["a", "c"]);
  assert.deepEqual(
    result.failed.map((item) => item.job),
    ["b"],
  );
});

test("a second model is another set-up model", () => {
  assert.equal(anotherModel("gpt-4.1", ["gpt-4.1", "gpt-4o"]), "gpt-4o");
  assert.equal(anotherModel("gpt-4.1", ["gpt-4.1"]), null);
});
