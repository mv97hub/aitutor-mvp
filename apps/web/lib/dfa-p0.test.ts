import assert from "node:assert/strict";
import test from "node:test";

import * as learnMod from "./learn.ts";

test("DFA-01: later topics look selectable, crowns distinguish Silver vs Gold, and URLs stay in fence", () => {
  const api = learnMod as Record<string, unknown>;
  assert.equal(typeof api.isTopicLocked, "function", "Expected isTopicLocked helper in lib/learn.ts");
  assert.equal(typeof api.canSelectTopic, "function", "Expected canSelectTopic helper in lib/learn.ts");
  assert.equal(typeof api.learnerTopicStatus, "function", "Expected learnerTopicStatus helper in lib/learn.ts");
  assert.equal(typeof api.crownTierForUnit, "function", "Expected crownTierForUnit helper in lib/learn.ts");
  assert.equal(typeof api.patchCardsForProgress, "function", "Expected patchCardsForProgress helper in lib/learn.ts");
  assert.equal(typeof api.isLearnerHrefInFence, "function", "Expected isLearnerHrefInFence helper in lib/learn.ts");

  const isTopicLocked = api.isTopicLocked as (u: { child_status?: string; status?: string; mastery?: string }) => boolean;
  const canSelectTopic = api.canSelectTopic as (u?: { child_status?: string; status?: string; mastery?: string }) => boolean;
  const learnerTopicStatus = api.learnerTopicStatus as (label?: string, status?: string, mastery?: string) => string;
  assert.equal(isTopicLocked({ child_status: "Locked", status: "not_started", mastery: "" }), true);
  assert.equal(isTopicLocked({ child_status: "Up Next", status: "not_started", mastery: "" }), false);
  assert.equal(canSelectTopic({ child_status: "Locked", status: "not_started", mastery: "" }), true);
  assert.equal(canSelectTopic({ child_status: "Up Next", status: "not_started", mastery: "" }), true);
  assert.equal(learnerTopicStatus("Locked", "not_started", "", true), "Up Next");
  assert.equal(learnerTopicStatus("Up Next", "not_started", "", true), "Up Next");
  assert.equal(learnerTopicStatus("Locked", "not_started", "", false), "");
  assert.equal(learnerTopicStatus("Up Next", "not_started", "", false), "");
  assert.equal(learnerTopicStatus("In Progress", "in_progress", "", false), "In Progress");

  const crownTierForUnit = api.crownTierForUnit as (u: {
    status?: string;
    mastery?: string;
    revealed_blocks_count?: number;
  }) => string;
  assert.equal(crownTierForUnit({ status: "completed", mastery: "known", revealed_blocks_count: 0 }), "gold_independent");
  assert.equal(crownTierForUnit({ status: "completed", mastery: "known", revealed_blocks_count: 1 }), "silver_guided");
  assert.equal(crownTierForUnit({ status: "completed", mastery: "fragile", revealed_blocks_count: 0 }), "silver_guided");
  assert.equal(crownTierForUnit({ status: "in_progress", mastery: "", revealed_blocks_count: 0 }), "none");

  const isLearnerHrefInFence = api.isLearnerHrefInFence as (href: string, studentId: string) => boolean;
  assert.equal(isLearnerHrefInFence("/learn/stu-1", "stu-1"), true);
  assert.equal(isLearnerHrefInFence("/learn/stu-1/course/c-1", "stu-1"), true);
  assert.equal(isLearnerHrefInFence("/learn/stu-1/course/c-1/exam?phase=post", "stu-1"), true);
  assert.equal(isLearnerHrefInFence("/learn", "stu-1"), false);
  assert.equal(isLearnerHrefInFence("/kc-progress?student=stu-1", "stu-1"), false);
  assert.equal(isLearnerHrefInFence("/parent", "stu-1"), false);
});

test("DFA-02: Substep stage bar percent, fast-track star burst & skip toast", () => {
  const api = learnMod as Record<string, unknown>;
  assert.equal(typeof api.stageBarPercent, "function", "Expected stageBarPercent helper in lib/learn.ts");
  assert.equal(typeof api.fastTrackToastLabel, "function", "Expected fastTrackToastLabel helper in lib/learn.ts");

  const stageBarPercent = api.stageBarPercent as (s: {
    status?: string;
    stage_completion_pct?: number;
    completion_pct?: number;
  }) => number;
  assert.equal(stageBarPercent({ status: "in_progress", stage_completion_pct: 39, completion_pct: 0 }), 39);
  assert.equal(stageBarPercent({ status: "completed", stage_completion_pct: 100, completion_pct: 100 }), 100);
  assert.equal(stageBarPercent({ status: "in_progress", items: { core_shown: 2, core_total: 3 } }), 67);

  const fastTrackToastLabel = api.fastTrackToastLabel as (delta: number) => string | null;
  assert.equal(fastTrackToastLabel(0), null);
  assert.match(fastTrackToastLabel(2) ?? "", /Fast-Tracked!.*2.*\+20 ★/);

  const burst = learnMod.starBurst([], [
    { id: "b1", status: "completed", outcome: "passed", attempts: 1 },
    { id: "b2", status: "completed", outcome: "fast_tracked", attempts: 0 },
  ]);
  assert.equal(burst.award, 25); // 15 (b1 first-try) + 10 (b2 fast-tracked)
});

test("DFA-03: Multi-item warmup queue progression & in-fence Trophy / Blind Exam URLs", () => {
  const api = learnMod as Record<string, unknown>;
  assert.equal(typeof api.advanceWarmupIndex, "function", "Expected advanceWarmupIndex helper in lib/learn.ts");
  assert.equal(typeof api.trophyHomeHref, "function", "Expected trophyHomeHref helper in lib/learn.ts");
  assert.equal(typeof api.blindExamHref, "function", "Expected blindExamHref helper in lib/learn.ts");

  const advanceWarmupIndex = api.advanceWarmupIndex as (
    total: number,
    currentIndex: number,
  ) => { nextIndex: number; allDone: boolean; counterLabel: string };
  const step1 = advanceWarmupIndex(2, 0);
  assert.equal(step1.nextIndex, 1);
  assert.equal(step1.allDone, false);
  assert.equal(step1.counterLabel, "Warmup 2 of 2");
  const step2 = advanceWarmupIndex(2, 1);
  assert.equal(step2.allDone, true);

  const trophyHref = (api.trophyHomeHref as (homeHref: string, courseId: string) => string)("/learn/stu-1", "course-9");
  assert.equal(trophyHref, "/learn/stu-1?trophy=course-9");
  const examHref = (api.blindExamHref as (basePath: string, studentId: string, courseId: string, phase: "pre" | "post") => string)(
    "/learn",
    "stu-1",
    "course-9",
    "post",
  );
  assert.equal(examHref, "/learn/stu-1/course/course-9/exam?phase=post");
});
