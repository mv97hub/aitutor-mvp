import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

import { stageSessionAction } from "./stage-session.ts";

const webRoot = join(dirname(fileURLToPath(import.meta.url)), "..");
const FINISHED = "235ceffb-2491-46f1-bdad-701bebfe8079";
const STUCK = "e073db85-b041-454a-a1b3-98da4c979df9";

function source(path: string): string {
  return readFileSync(join(webRoot, path), "utf8");
}

test("a finished stage with no session query loads that chat and does not open another", () => {
  const finished = {
    id: FINISHED,
    status: "completed",
    updated_at: "2026-12-06T21:10:57Z",
    kc_id: "elizabethan",
    course_id: "shakespeare",
  };
  assert.deepEqual(stageSessionAction([finished], "shakespeare", "elizabethan"), {
    kind: "load",
    sessionId: FINISHED,
  });
  assert.deepEqual(stageSessionAction([finished], "shakespeare", "other"), { kind: "open" });
});

test("an in-progress stage refresh keeps that session", () => {
  const action = stageSessionAction(
    [
      {
        id: FINISHED,
        status: "completed",
        updated_at: "2026-12-06T21:10:57Z",
        kc_id: "elizabethan",
        course_id: "shakespeare",
      },
      {
        id: STUCK,
        status: "in_progress",
        updated_at: "2026-12-06T21:14:01Z",
        kc_id: "elizabethan",
        course_id: "shakespeare",
      },
    ],
    "shakespeare",
    "elizabethan",
  );
  assert.deepEqual(action, { kind: "load", sessionId: STUCK });
});

test("both stage pages load a named session and put a new id in the URL", () => {
  for (const path of [
    "app/learn/[studentId]/course/[courseId]/stage/[kcId]/page.tsx",
    "app/learn-mobile/[studentId]/course/[courseId]/stage/[kcId]/page.tsx",
  ]) {
    const page = source(path);
    assert.match(page, /stageSessionAction/);
    assert.match(page, /query\.session/);
    assert.match(page, /redirect\(/);
    assert.match(page, /learnStagePath/);
    const openBranch = page.slice(page.indexOf("stageSessionAction"));
    assert.ok(openBranch.indexOf('kind === "load"') < openBranch.indexOf("fast_open: true"));
    assert.match(page, /fast_open: true/);
  }
});
