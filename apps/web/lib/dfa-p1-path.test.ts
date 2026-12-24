import assert from "node:assert/strict";
import test from "node:test";

import * as learnMod from "./learn.ts";

test("DFA-06: Winding Path stone coordinates, stage studio route split & active frontier selection", () => {
  const api = learnMod as Record<string, unknown>;
  assert.equal(typeof api.learnStagePath, "function", "Expected learnStagePath helper in lib/learn.ts");
  assert.equal(typeof api.stoneHorizontalOffsetPx, "function", "Expected stoneHorizontalOffsetPx helper in lib/learn.ts");
  assert.equal(typeof api.findFrontierStoneId, "function", "Expected findFrontierStoneId helper in lib/learn.ts");

  const learnStagePath = api.learnStagePath as (
    basePath: string,
    studentId: string,
    courseId: string,
    kcId: string,
  ) => string;
  const stageHref = learnStagePath("/learn", "stu-1", "course-2", "kc-7");
  assert.equal(stageHref, "/learn/stu-1/course/course-2/stage/kc-7");
  assert.equal(learnMod.isLearnerHrefInFence(stageHref, "stu-1"), true);

  const stoneHorizontalOffsetPx = api.stoneHorizontalOffsetPx as (index: number) => number;
  const offsets = [0, 1, 2, 3, 4].map(stoneHorizontalOffsetPx);
  // S-curve waves left and right around center 0 without exceeding +/- 64px on mobile
  assert.equal(offsets[0], 0);
  assert.ok(offsets.some((v) => v > 0) && offsets.some((v) => v < 0));
  assert.ok(offsets.every((v) => Math.abs(v) <= 64));

  const findFrontierStoneId = api.findFrontierStoneId as (
    units: { stones: { id: string; stone_type: string; child_status: string }[] }[],
  ) => string | null;
  const frontier = findFrontierStoneId([
    {
      stones: [
        { id: "pre", stone_type: "pre_exam", child_status: "Up Next" },
        { id: "s1", stone_type: "concept", child_status: "Mastered" },
        { id: "s2", stone_type: "concept", child_status: "In Progress" },
      ],
    },
    {
      stones: [{ id: "s3", stone_type: "concept", child_status: "Locked" }],
    },
  ]);
  assert.equal(frontier, "s2");

  const jumped = findFrontierStoneId([
    {
      stones: [
        { id: "s1", stone_type: "concept", child_status: "Up Next", status: "not_started" },
        { id: "s2", stone_type: "concept", child_status: "Locked", status: "not_started" },
        { id: "s3", stone_type: "concept", child_status: "In Progress", status: "in_progress" },
      ],
    },
  ]);
  assert.equal(jumped, "s1");
});
