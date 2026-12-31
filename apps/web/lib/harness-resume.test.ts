import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

import { restartableRunIds, runningRunIds, startNeedsResume } from "./harness-resume.ts";

test("only runs still marked running are restarted", () => {
  assert.deepEqual(
    runningRunIds([
      { id: "run-a", status: "running" },
      { id: "run-b", status: "paused" },
      { id: "run-c", status: "completed" },
      { id: "run-d", status: "queued" },
      { status: "running" },
    ]),
    ["run-a"],
  );
  assert.deepEqual(runningRunIds(null), []);
});

test("a restart also resumes a stalled run", () => {
  assert.deepEqual(
    restartableRunIds([
      { id: "run-a", status: "running" },
      { id: "run-b", status: "stalled" },
      { id: "run-c", status: "paused" },
    ]),
    ["run-a", "run-b"],
  );
  assert.equal(startNeedsResume("stalled"), true);
  assert.equal(startNeedsResume("running"), false);
});

test("the web process starts a running harness run again after a restart", () => {
  const boot = readFileSync(new URL("../instrumentation.ts", import.meta.url), "utf8");
  assert.match(boot, /resumeRunningHarnessRuns/);
  const start = readFileSync(new URL("./harness-start.ts", import.meta.url), "utf8");
  assert.match(start, /export async function resumeRunningHarnessRuns/);
  assert.match(start, /startNeedsResume/);
  assert.match(start, /stopBackgroundRun/);
  assert.match(start, /\/resume/);
  assert.match(start, /while \(backgroundRunActive\(id\)\)/);
  const runner = readFileSync(new URL("./harness-runner.ts", import.meta.url), "utf8");
  assert.match(runner, /transport\.heartbeat/);
  assert.match(runner, /!signal\?\.aborted && run\.status === "running"/);
  const background = readFileSync(new URL("./harness-background.ts", import.meta.url), "utf8");
  assert.match(background, /LOOP_HEARTBEAT_MS/);
  assert.match(background, /setInterval/);
});

test("child and tutor model calls stop instead of hanging the run", () => {
  const child = readFileSync(new URL("../app/api/kc/harness/child/route.ts", import.meta.url), "utf8");
  const speak = readFileSync(new URL("../app/api/kc/tutor/speak/route.ts", import.meta.url), "utf8");
  const answer = readFileSync(new URL("../app/api/kc/tutor/answer/route.ts", import.meta.url), "utf8");
  const tutorCall = readFileSync(new URL("./tutor-model-call.ts", import.meta.url), "utf8");
  assert.match(child, /abortSignal: modelCallSignal\(\)/);
  assert.match(tutorCall, /abortSignal: modelCallSignal\(\)/);
  assert.match(speak, /streamTutorObject/);
  assert.match(answer, /streamTutorObject/);
});
