import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

import { draftGoalsLessons, GOALS_DRAFT_ATTEMPTS, lessonsToDraft, type GoalsDraftLesson } from "./kc-goals-draft.ts";

const LESSONS: GoalsDraftLesson[] = [
  { id: "a", title: "The bell", hand_edited: false },
  { id: "b", title: "The food", hand_edited: true },
  { id: "c", title: "The return", hand_edited: false },
];

test("a hand-edited lesson is skipped unless the creator confirms", () => {
  assert.deepEqual(
    lessonsToDraft(LESSONS).draft.map((lesson) => lesson.id),
    ["a", "c"],
  );
  assert.deepEqual(
    lessonsToDraft(LESSONS).skipped.map((lesson) => lesson.id),
    ["b"],
  );
  assert.deepEqual(
    lessonsToDraft(LESSONS, { confirm: true }).draft.map((lesson) => lesson.id),
    ["a", "b", "c"],
  );
  assert.deepEqual(
    lessonsToDraft(LESSONS, { nodeId: "b" }).skipped.map((lesson) => lesson.id),
    ["b"],
  );
});

test("the drafting step writes with a stubbed model and checks each lesson", async () => {
  const writes: string[] = [];
  const result = await draftGoalsLessons(LESSONS, {
    writeLesson: async (lesson) => {
      writes.push(lesson.id);
    },
    checkLesson: async () => [],
  });
  assert.deepEqual(writes.sort(), ["a", "c"]);
  assert.deepEqual(
    result.written.map((lesson) => lesson.id).sort(),
    ["a", "c"],
  );
  assert.deepEqual(
    result.skipped.map((lesson) => lesson.id),
    ["b"],
  );
  assert.equal(result.failed.length, 0);
});

test("a lesson that fails the check is redrafted, then reported if it still fails", async () => {
  const writes: string[] = [];
  let checks = 0;
  const result = await draftGoalsLessons(
    [{ id: "a", title: "The bell", hand_edited: false }],
    {
      writeLesson: async (lesson) => {
        writes.push(lesson.id);
      },
      checkLesson: async () => {
        checks += 1;
        return checks < GOALS_DRAFT_ATTEMPTS ? ["The big question must be 8 to 200 characters."] : [];
      },
    },
  );
  assert.equal(writes.length, GOALS_DRAFT_ATTEMPTS);
  assert.equal(result.written.length, 1);
  assert.equal(result.failed.length, 0);

  const failedWrites: string[] = [];
  const failed = await draftGoalsLessons(
    [{ id: "a", title: "The bell", hand_edited: false }],
    {
      writeLesson: async (lesson) => {
        failedWrites.push(lesson.id);
      },
      checkLesson: async () => ["A lesson needs one or two curiosity hooks."],
    },
  );
  assert.equal(failedWrites.length, GOALS_DRAFT_ATTEMPTS);
  assert.equal(failed.written.length, 0);
  assert.equal(failed.failed[0]?.lesson.id, "a");
  assert.match(failed.failed[0]?.problems[0] || "", /curiosity hooks/);
});

test("the course creator calls the existing lesson write", () => {
  const draft = readFileSync(new URL("./kc-goals-draft.ts", import.meta.url), "utf8");
  const panel = readFileSync(new URL("../components/KcGoalsDraft.tsx", import.meta.url), "utf8");
  const route = readFileSync(new URL("../app/api/kc/course-draft/route.ts", import.meta.url), "utf8");
  assert.match(draft, /action: "lesson"/);
  assert.match(panel, /writeGoalsLesson/);
  assert.match(route, /\/kc\/nodes\/\$\{nodeId\}\/creator-prompt/);
  assert.match(route, /\/kc\/nodes\/\$\{nodeId\}\/lesson/);
});
