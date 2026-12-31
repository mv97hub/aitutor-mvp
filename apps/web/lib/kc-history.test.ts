import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

test("KC Course Creator shows course and component history read-only", () => {
  const studio = readFileSync(new URL("../components/KcStudio.tsx", import.meta.url), "utf8");
  const courseHistory = readFileSync(new URL("../components/KcCourseHistory.tsx", import.meta.url), "utf8");
  assert.match(studio, /<KcCourseHistory text=\{course\.history \?\? ""\} startOpen \/>/);
  assert.doesNotMatch(studio, /function HistoryLog/);
  assert.doesNotMatch(studio, /name="history"/);
  assert.doesNotMatch(studio, /contentEditable/);
  assert.match(courseHistory, /useState\(startOpen\)/);
  assert.match(courseHistory, /Course history/);
  assert.match(courseHistory, /type="button"/);
  assert.match(courseHistory, /aria-expanded=\{open\}/);
  assert.match(courseHistory, /aria-label="Course history"/);
  assert.match(courseHistory, /hidden=\{!open\}/);
  assert.doesNotMatch(courseHistory, /name="history"/);
  assert.doesNotMatch(courseHistory, /contentEditable/);
  assert.doesNotMatch(courseHistory, /<textarea/);
  assert.doesNotMatch(courseHistory, /<input/);
});
