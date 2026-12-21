import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

import type { KcPipeline } from "./kc.ts";
import { runStage } from "./kc-stage.ts";
import {
  buildPercent,
  buildPieceCount,
  buildProgress,
  lessonDescriptionStatus,
  minutesLeft,
  type BuildSnapshot,
} from "./parent-build.ts";

function pipeline(extra: Partial<KcPipeline> = {}): KcPipeline {
  return {
    stage: "edit_blueprint",
    next: null,
    brief: "",
    questions: [],
    answers: [],
    standards: [],
    standards_source: "",
    coverage: null,
    blueprint: null,
    approved: false,
    units_total: 0,
    units_done: 0,
    descriptions: {},
    review: null,
    pushed: false,
    missing: [],
    draft: null,
    ...extra,
  };
}

function snap(extra: Partial<BuildSnapshot> = {}): BuildSnapshot {
  return {
    unitsDone: 0,
    unitsTotal: 2,
    checked: false,
    pushed: false,
    lessonsDone: 0,
    lessonsTotal: 2,
    finalCheck: false,
    ...extra,
  };
}

test("the build bar never moves backwards", () => {
  const early = snap({ unitsDone: 2, checked: true, pushed: true });
  const high = buildProgress(0, early);
  assert.equal(buildPieceCount(early).done, 4);
  assert.equal(buildPieceCount(early).total, 7);
  assert.equal(buildPercent(high), 57);
  const reportedLower = snap({ unitsDone: 0 });
  assert.equal(buildProgress(high, reportedLower), high);
  const activities = snap({ unitsDone: 2, checked: true, pushed: true, lessonsDone: 1 });
  assert.ok(buildProgress(high, activities) > high);
  assert.equal(buildProgress(0.1, snap({ unitsDone: 1 })), buildProgress(0, snap({ unitsDone: 1 })));
});

test("a lesson shows a word for its description, and time waits for two units", () => {
  assert.equal(lessonDescriptionStatus(0, 1, 1, null), "Ready");
  assert.equal(lessonDescriptionStatus(1, 1, 1, null), "Writing");
  assert.equal(lessonDescriptionStatus(1, 1, null, 1), "Waiting");
  assert.equal(lessonDescriptionStatus(1, 1, null, 1, true), "Running");
  assert.equal(lessonDescriptionStatus(1, 1, 1, 1, true), "Writing");
  assert.equal(lessonDescriptionStatus(2, 1, null, null), "Waiting");
  assert.equal(lessonDescriptionStatus(2, 1, null, null, true), "Running");
  assert.equal(minutesLeft(1, 120000, 2), "");
  assert.equal(minutesLeft(2, 120000, 2), "about 2 minutes left");
  assert.equal(minutesLeft(2, 120000, 0), "");
});

test("a failed unit reruns only that unit", async () => {
  const prompts: string[] = [];
  const kept: number[] = [];
  let failed = false;
  const unit = {
    title: "One",
    summary: "A unit.",
    components: [{ ref: "c1", title: "One", summary: "Teaches it.", prerequisites: [] }],
  };
  await runStage(
    { stage: "blueprint", unit: null },
    {
      bundle: async () => ({
        model: "gpt-4.1",
        system_prompt: "Plan.",
        user_prompt: "Go.",
        schema: {},
        combine: "blueprint",
        calls: [1, 2].map((number) => ({
          label: `Blueprint unit ${number} of 2`,
          system_prompt: `Plan unit ${number}.`,
          user_prompt: `Plan unit ${number}.`,
          schema: {},
        })),
      }),
      generate: async (input) => {
        prompts.push(input.prompt);
        if (input.prompt === "Plan unit 2." && !failed) {
          failed = true;
          throw new Error("Return exactly 1 component.");
        }
        return { outcomes: ["Name it.", "Use it."], unit };
      },
      keep: async (_part, index) => {
        kept.push(index);
      },
      store: async (result) => {
        const stored = result as { units: { title: string }[] };
        assert.equal(stored.units.length, 2);
        return pipeline();
      },
    },
    () => {},
  );
  assert.deepEqual(prompts, ["Plan unit 1.", "Plan unit 2.", "Plan unit 2."]);
  assert.match(prompts.join(" "), /Plan unit 2/);
  assert.deepEqual(kept, [0, 1]);
});

test("a stored unit is not written again when the stage resumes", async () => {
  const prompts: string[] = [];
  const saved = {
    outcomes: ["Name it.", "Use it."],
    unit: {
      title: "Saved",
      summary: "Already stored.",
      components: [{ ref: "c1", title: "Saved", summary: "Teaches it.", prerequisites: [] }],
    },
  };
  let storedTitle = "";
  await runStage(
    { stage: "review", unit: null },
    {
      bundle: async () => ({
        model: "gpt-4.1",
        system_prompt: "Review.",
        user_prompt: "Go.",
        schema: {},
        combine: "blueprint",
        landed: [saved],
        calls: [1, 2].map((number) => ({
          label: `Unit ${number}`,
          system_prompt: "Review.",
          user_prompt: `Plan unit ${number}.`,
          schema: {},
        })),
      }),
      generate: async (input) => {
        prompts.push(input.prompt);
        return {
          unit: {
            title: "Second",
            summary: "New.",
            components: [{ ref: "c2", title: "Second", summary: "Teaches it.", prerequisites: [] }],
          },
        };
      },
      store: async (result) => {
        storedTitle = (result as { units: { title: string }[] }).units.map((item) => item.title).join(",");
        return pipeline();
      },
    },
    () => {},
  );
  assert.deepEqual(prompts, ["Plan unit 2."]);
  assert.equal(storedTitle, "Saved,Second");
});

test("the build page writes descriptions, checks the course, and pushes", () => {
  const page = readFileSync(new URL("../components/parent/builder/ParentBuild.tsx", import.meta.url), "utf8");
  assert.match(page, /action: "server-build"/);
  assert.match(page, /parent-build-state/);
  assert.match(page, /Writing/);
  assert.match(page, /Running/);
  assert.doesNotMatch(page, /Needs another try/);
  assert.match(page, /Try again/);
  assert.match(page, /Try with another model/);
  assert.doesNotMatch(page, /stage: "blueprint"|from "ai"|@ai-sdk/);
  const server = readFileSync(new URL("./parent-server-build.ts", import.meta.url), "utf8");
  assert.match(server, /stage === "unit"/);
  assert.match(server, /stage === "review"/);
  assert.match(server, /\/push/);
  assert.match(server, /parent-build\/lesson/);
  assert.match(server, /writeLessons\(/);
  assert.match(server, /replyAttempts: 4/);
  assert.match(server, /retriedHeld/);
  assert.doesNotMatch(server, /stage: "blueprint"|request\.signal/);
});
