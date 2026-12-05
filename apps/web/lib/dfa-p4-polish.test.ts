import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

import {
  activeCosmeticClasses,
  buildCheckFeedbackSheet,
  buildWindingTrailSegments,
  evaluateDraftConceptCoverage,
  sentenceStartersForRung4,
} from "./learn.ts";

test("buildWindingTrailSegments emits smooth SVG cubic Bezier paths matching completed vs upcoming segments", () => {
  assert.deepEqual(buildWindingTrailSegments([]), []);
  assert.deepEqual(buildWindingTrailSegments([{ offsetPx: 0, completed: true }]), []);

  const segs = buildWindingTrailSegments([
    { offsetPx: 0, completed: true },
    { offsetPx: 54, completed: true },
    { offsetPx: 0, completed: false },
    { offsetPx: -54, completed: false },
  ]);
  assert.equal(segs.length, 3);
  assert.equal(segs[0].completed, true);
  assert.equal(segs[1].completed, false);
  assert.equal(segs[2].completed, false);
  assert.match(segs[0].d, /^M \d+(?:\.\d+)? \d+(?:\.\d+)? C /);
});

test("activeCosmeticClasses maps unlocked Scholar Workshop cosmetics to live avatar frame & trail classes", () => {
  assert.deepEqual(activeCosmeticClasses([]), { avatarFrameClass: "", pathTrailClass: "" });
  assert.deepEqual(activeCosmeticClasses(["frame_botanical"]), {
    avatarFrameClass: "dfa-frame-botanical",
    pathTrailClass: "",
  });
  assert.deepEqual(activeCosmeticClasses(["frame_botanical", "frame_starlight", "trail_aurora"]), {
    avatarFrameClass: "dfa-frame-starlight",
    pathTrailClass: "dfa-trail-aurora",
  });
});

test("buildCheckFeedbackSheet produces encouraging <100ms feedback sheets with zero shame wording", () => {
  const first = buildCheckFeedbackSheet({ award: 15, firstTry: true, revealed: false });
  assert.equal(first.tone, "gold");
  assert.match(first.headline, /First-Try Pass/i);
  assert.equal(first.showFollowUpAction, true);

  const recovery = buildCheckFeedbackSheet({ award: 10, firstTry: false, revealed: false });
  assert.equal(recovery.tone, "teal");
  assert.match(recovery.headline, /Hard Recovery|Worked Through/i);

  const guided = buildCheckFeedbackSheet({ award: 5, firstTry: false, revealed: true });
  assert.equal(guided.tone, "amber");
  assert.doesNotMatch(`${guided.headline} ${guided.detail}`.toLowerCase(), /fail|wrong|lose|heart|penalt/);
});

test("evaluateDraftConceptCoverage and sentenceStartersForRung4 track live own-words coverage without spoilers", () => {
  const cov = evaluateDraftConceptCoverage(
    ["keystone species", "herbivore grazing", "indirect ripple effect"],
    "Sea otters act as a keystone species because they reduce herbivore grazing on kelp.",
  );
  assert.equal(cov[0].covered, true);
  assert.equal(cov[1].covered, true);
  assert.equal(cov[2].covered, false);

  const tbStarters = sentenceStartersForRung4("teach_back");
  const socStarters = sentenceStartersForRung4("socratic");
  assert.ok(tbStarters.length >= 3);
  assert.ok(socStarters.length >= 3);
  for (const chip of [...tbStarters, ...socStarters]) {
    assert.ok(chip.trim().split(/\s+/).length <= 4, `starter too long: ${chip}`);
  }
});

test("Mobile Winding Path hub, dedicated mobile stage route, CheckFeedbackSheet & Habit celebration wiring stay in-fence", () => {
  const root = path.resolve(import.meta.dirname, "..");
  const mobileCoursePage = fs.readFileSync(
    path.join(root, "app/learn-mobile/[studentId]/course/[courseId]/page.tsx"),
    "utf8",
  );
  const mobileStagePage = fs.readFileSync(
    path.join(root, "app/learn-mobile/[studentId]/course/[courseId]/stage/[kcId]/page.tsx"),
    "utf8",
  );
  const kcLesson = fs.readFileSync(path.join(root, "components/learn/KcLesson.tsx"), "utf8");
  const celebration = fs.readFileSync(
    path.join(root, "components/learn/celebrate/StageCelebrationModal.tsx"),
    "utf8",
  );

  assert.ok(mobileCoursePage.includes("CoursePathHub"));
  assert.ok(mobileStagePage.includes("fast_open: true"));
  assert.ok(kcLesson.includes("CheckFeedbackSheet"));
  assert.ok(celebration.includes("habits"));
});
