import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

const webRoot = join(dirname(fileURLToPath(import.meta.url)), "..");

function source(path: string): string {
  return readFileSync(join(webRoot, path), "utf8");
}

test("learn debug sits immediately left of Guidebook and reuses the stored transcript", () => {
  const bar = source("components/learn/LearnQuestPanel.tsx");
  const tools = bar.slice(bar.indexOf('className="learn-course-tools"'), bar.indexOf("learn-tutor-chip"));
  assert.ok(tools.indexOf("learn-debug-toggle") < tools.indexOf("Guidebook"));
  assert.match(tools, /aria-controls="kc-debug-panel"/);

  const tutor = source("components/KcTutor.tsx");
  assert.match(tutor, /showDebug/);
  const railStart = tutor.indexOf('id="learn-session-sheet"');
  const rail = tutor.slice(railStart, tutor.indexOf("</aside>", railStart));
  assert.match(rail, /<GoalsSessionRail/);
  assert.match(rail, /<SessionPanels/);
  assert.equal(/debugOpen \?/.test(rail), false);

  const course = source("app/learn/[studentId]/course/[courseId]/page.tsx");
  const stage = source("app/learn/[studentId]/course/[courseId]/stage/[kcId]/page.tsx");
  assert.match(course, /loadSessionDebug/);
  assert.match(stage, /loadSessionDebug/);
  assert.equal(course.includes("variables={[]}"), false);
  assert.equal(stage.includes("variables={[]}"), false);
});

test("tutor debug reloads after each live chat turn", () => {
  const tutor = source("components/KcTutor.tsx");
  assert.match(tutor, /loadSessionDebug/);
  assert.match(tutor, /session\?\.revision/);
  assert.match(tutor, /session\?\.messages\.length/);
  assert.match(tutor, /<KcDebugPanel variables=\{liveVariables\} turns=\{liveTurns\} \/>/);
  assert.equal(tutor.includes("<KcDebugPanel variables={variables} turns={turns} />"), false);
});
