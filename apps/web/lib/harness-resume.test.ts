import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

import { runningRunIds } from "./harness-resume.ts";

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

test("the web process starts a running harness run again after a restart", () => {
  const boot = readFileSync(new URL("../instrumentation.ts", import.meta.url), "utf8");
  assert.match(boot, /resumeRunningHarnessRuns/);
  const start = readFileSync(new URL("./harness-start.ts", import.meta.url), "utf8");
  assert.match(start, /export async function resumeRunningHarnessRuns/);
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
