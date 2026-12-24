import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

import {
  componentProgress,
  goalsLessonProgress,
  progressLabel,
  progressPercent,
  studioMobileProgress,
  unitProgress,
} from "./kc-mobile-progress.ts";

test("goals courses count written lessons as completed and the rest as pending", () => {
  const progress = goalsLessonProgress([{ written: true }, { written: false }, { written: true }]);
  assert.deepEqual(progress, { completed: 2, pending: 1, total: 3, noun: "lesson" });
  assert.equal(progressLabel(progress), "2 completed · 1 pending");
  assert.equal(progressPercent(progress), 67);
});

test("the wizard unit counts stay the source when a course has no written-lesson list", () => {
  assert.deepEqual(unitProgress({ units_done: 0, units_total: 3 }), {
    completed: 0,
    pending: 3,
    total: 3,
    noun: "unit",
  });
  assert.equal(unitProgress({ units_done: 0, units_total: 0 }), null);
  assert.deepEqual(
    studioMobileProgress({
      lessonFormat: "items",
      goalsLessons: [],
      pipeline: { units_done: 1, units_total: 3 },
    }),
    { completed: 1, pending: 2, total: 3, noun: "unit" },
  );
  assert.deepEqual(
    studioMobileProgress({
      lessonFormat: "items",
      goalsLessons: [{ written: false }, { written: false }],
      pipeline: { units_done: 3, units_total: 3 },
    }),
    { completed: 0, pending: 2, total: 2, noun: "lesson" },
  );
});

test("the topic creator counts marked-complete components", () => {
  assert.deepEqual(componentProgress([{ marked_complete: true }, { marked_complete: false }]), {
    completed: 1,
    pending: 1,
    total: 2,
    noun: "component",
  });
});

test("mobile creator chrome and accordions keep the progress bar and the down arrow", () => {
  const fold = readFileSync(new URL("../components/KcMobileFold.tsx", import.meta.url), "utf8");
  const chrome = readFileSync(new URL("../components/KcMobileCreatorChrome.tsx", import.meta.url), "utf8");
  const studio = readFileSync(new URL("../components/KcStudio.tsx", import.meta.url), "utf8");
  const creator = readFileSync(new URL("../components/KcCreator.tsx", import.meta.url), "utf8");
  const studioPage = readFileSync(new URL("../app/kc-studio-mobile/page.tsx", import.meta.url), "utf8");
  const css = readFileSync(new URL("../app/globals.css", import.meta.url), "utf8");
  assert.match(fold, /kc-mobile-acc-arrow/);
  assert.match(chrome, /KcMobileProgress/);
  assert.match(studio, /studioMobileProgress/);
  assert.match(creator, /componentProgress/);
  assert.match(studioPage, /goals-draft/);
  assert.match(css, /\.kc-mobile-acc-arrow/);
  assert.match(css, /\.kc-mobile-acc\[open\].*kc-mobile-acc-arrow/);
  assert.match(css, /\.kc-mobile-progress/);
});
