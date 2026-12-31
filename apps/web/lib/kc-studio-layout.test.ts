import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

import {
  defaultAiOpen,
  defaultStudioPane,
  filterCoursesByTitle,
  lessonNeighbors,
  lessonOrder,
  pipelineUnfinished,
  studioPaneOf,
  workPanelOf,
} from "./kc-studio-layout.ts";

test("work panel follows the lesson or the outline page", () => {
  assert.equal(workPanelOf({}), "settings");
  assert.equal(workPanelOf({ panel: "maps" }), "maps");
  assert.equal(workPanelOf({ kc: "lesson-1", panel: "maps" }), "lesson");
  assert.equal(studioPaneOf("outline", "work"), "outline");
  assert.equal(studioPaneOf("nope", "work"), "work");
  assert.equal(defaultStudioPane({}), "courses");
  assert.equal(defaultStudioPane({ courseId: "c1" }), "work");
});

test("AI opens for an unfinished pipeline or chat, and stays closed on a finished lesson", () => {
  assert.equal(pipelineUnfinished({ pushed: false }), true);
  assert.equal(pipelineUnfinished({ pushed: true }), false);
  assert.equal(pipelineUnfinished({ pushed: false }, 2), false);
  assert.equal(defaultAiOpen({ unfinished: true }), true);
  assert.equal(defaultAiOpen({ unfinished: false }), false);
  assert.equal(defaultAiOpen({ kc: "lesson-1", unfinished: true }), false);
  assert.equal(defaultAiOpen({ mode: "chat", unfinished: false }), true);
});

test("previous and next lessons wrap across the outline", () => {
  const ids = lessonOrder(
    { groups: [{ components: [{ id: "a" }, { id: "b" }] }, { components: [{ id: "c" }] }] },
    ["p1"],
  );
  assert.deepEqual(ids, ["a", "b", "c", "p1"]);
  assert.deepEqual(lessonNeighbors(ids, "a"), { previous: "p1", next: "b" });
  assert.deepEqual(lessonNeighbors(ids, "p1"), { previous: "c", next: "a" });
  assert.deepEqual(lessonNeighbors(["only"], "only"), { previous: null, next: null });
});

test("course search matches the title only", () => {
  const courses = [
    { id: "1", title: "Ice and heat" },
    { id: "2", title: "Water cycle" },
  ];
  assert.deepEqual(
    filterCoursesByTitle(courses, "ice").map((row) => row.id),
    ["1"],
  );
  assert.equal(filterCoursesByTitle(courses, "  ").length, 2);
});

test("the studio keeps the current forms, disable, and the phone bar", () => {
  const studio = readFileSync(new URL("../components/KcStudio.tsx", import.meta.url), "utf8");
  const settings = readFileSync(new URL("../components/KcIntakeForm.tsx", import.meta.url), "utf8");
  const actions = readFileSync(new URL("../components/KcStudioActions.tsx", import.meta.url), "utf8");
  const manage = readFileSync(new URL("../app/manage-kc-courses/page.tsx", import.meta.url), "utf8");
  const docs = readFileSync(new URL("../app/documentation/page.tsx", import.meta.url), "utf8");
  const css = readFileSync(new URL("../app/globals.css", import.meta.url), "utf8");
  assert.match(studio, /aria-label="Courses"/);
  assert.match(studio, /aria-label="Outline"/);
  assert.match(studio, /aria-label="Work"/);
  assert.match(studio, /aria-label="AI"/);
  assert.match(studio, /KcCourseSettings/);
  assert.match(studio, /KcGoalsEditor/);
  assert.match(studio, /KcPipelinePanel/);
  assert.match(studio, /KcCourseChat/);
  assert.match(studio, /kc-studio-bar/);
  assert.doesNotMatch(studio, /Manage KC courses/);
  assert.match(settings, /Steering mode/);
  assert.match(settings, /Advanced/);
  assert.match(actions, /\/disable/);
  assert.match(actions, /\/delete/);
  assert.match(actions, /children will no longer see/i);
  assert.match(manage, /redirect/);
  assert.match(manage, /\/kc-studio/);
  assert.doesNotMatch(docs, /manage-kc-courses/);
  assert.doesNotMatch(docs, /Manage KC courses/);
  assert.match(css, /\.kc-mobile-creator \.kc-studio-bar \{[^}]*left: 16px;[^}]*right: 16px;/s);
  assert.match(css, /\.kc-mobile-creator \.kc-studio-bar button \{[^}]*white-space: nowrap;/s);
});
