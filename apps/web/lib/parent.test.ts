import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

import {
  childCountLabel,
  knownId,
  landingPathFor,
  lessonCountLabel,
  parentChildHref,
  parentChats,
  parentCourseAges,
  parentCourseDay,
  parentCourseLine,
  parentCourses,
  parentDraftNote,
  parentHome,
  parentLibrary,
  parentLibraryCourse,
  parentProgress,
  parentSettings,
  parentTabs,
  splitParentCourses,
  toggledIds,
  type ParentCourse,
} from "./parent.ts";

const id = "11111111-2222-3333-4444-555555555555";
const child = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee";

function source(path: string): string {
  return readFileSync(new URL(path, import.meta.url), "utf8");
}

test("parent paths stay under /parent", () => {
  assert.equal(parentHome(id), `/parent/${id}`);
  assert.equal(parentSettings(id), `/parent/${id}/settings`);
  assert.equal(parentChats(id, child), `/parent/${id}/child/${child}/chats`);
  assert.equal(parentProgress(id, child), `/parent/${id}/child/${child}/progress`);
  assert.equal(parentProgress(id, child, "c 1"), `/parent/${id}/child/${child}/progress?course=c%201`);
  for (const path of [parentHome(id), parentSettings(id), parentChats(id, child), parentProgress(id, child, id)]) {
    assert.ok(path.startsWith("/parent/"), path);
    assert.ok(!path.startsWith("/learn"), path);
  }
});

test("ids must be UUIDs", () => {
  assert.equal(knownId(` ${id} `), id);
  assert.equal(knownId("sam"), null);
  assert.equal(knownId(undefined), null);
  assert.equal(knownId("../admin"), null);
});

test("a new parent or one with no children lands on settings first", () => {
  assert.equal(landingPathFor({ id, child_count: 0 }), parentSettings(id));
  assert.equal(landingPathFor({ id, child_count: 2 }), parentHome(id));
  assert.equal(childCountLabel(0), "No children linked yet");
  assert.equal(childCountLabel(1), "1 child");
  assert.equal(childCountLabel(3), "3 children");
});

test("ticking a child adds it once and unticking removes it", () => {
  assert.deepEqual(toggledIds([], "a", true), ["a"]);
  assert.deepEqual(toggledIds(["a"], "a", true), ["a"]);
  assert.deepEqual(toggledIds(["a", "b"], "a", false), ["b"]);
  assert.deepEqual(toggledIds(["b"], "a", false), ["b"]);
});

test("the shared transcript only reads prompts when debug is on", () => {
  const view = source("../components/KcSessionView.tsx");
  assert.match(view, /debug = false/);
  assert.match(view, /debug\s*\?\s*promptsOnTranscript/);
  const admin = source("../components/ViewKcChats.tsx");
  assert.match(admin, /session=\{session\}/);
  assert.match(admin, /\bdebug\b/);
  assert.match(admin, /downloadKcChat\(session\)/);
  const parent = source("../components/parent/ParentChats.tsx");
  assert.match(parent, /<SessionView session=\{session\} heading="work" \/>/);
  assert.doesNotMatch(parent, /debug|PromptDialog|AdminFrame|downloadKcChat|Download/);
});

test("the parent chat type has no prompts key", () => {
  const types = source("./parent.ts");
  const detail = types.slice(types.indexOf("export type ParentChatDetail"), types.indexOf("/** Ids are UUIDs"));
  assert.doesNotMatch(detail, /prompts/);
});

test("progress takes an area so parent links never leave /parent", () => {
  const progress = source("../components/KcCourseProgress.tsx");
  assert.match(progress, /export type ProgressArea/);
  assert.match(progress, /area \? areaCourseHref\(area, course\.id\)/);
  assert.match(progress, /progressPath: string/);
  assert.match(progress, /\{area \? null : \(/);
  const page = source("../app/parent/[parentId]/child/[studentId]/progress/page.tsx");
  assert.match(page, /area=\{\{/);
  assert.doesNotMatch(page, /["`]\/(learn|kc-progress)/);
});

test("the child menu changes chats and progress and stays put on the dashboard", () => {
  assert.equal(parentChildHref("chats", id, child), parentChats(id, child));
  assert.equal(parentChildHref("progress", id, child), parentProgress(id, child));
  assert.equal(parentChildHref("home", id, child), null);
  assert.equal(parentChildHref("settings", id, child), null);
});

test("dashboard, settings, chats, and parent progress share one parent frame", () => {
  for (const path of [
    "../components/parent/ParentDashboard.tsx",
    "../components/parent/ParentSettings.tsx",
    "../components/parent/ParentChats.tsx",
    "../app/parent/[parentId]/child/[studentId]/progress/page.tsx",
  ]) {
    assert.match(source(path), /ParentFrame/);
  }
  const frame = source("../components/parent/ParentFrame.tsx");
  assert.match(frame, /Parent portal · \{parentName\}/);
  assert.match(frame, /ds-top-btn/);
  assert.match(frame, /aria-label="Child"/);
  assert.match(frame, /parentChildHref/);
  assert.match(frame, /parentTabs/);
  const labels = parentTabs(id).map((tab) => tab.label);
  for (const label of ["Dashboard", "Chats", "Progress", "Settings"]) {
    assert.ok(labels.includes(label), label);
  }
  assert.match(frame, /Choose a child first/);
  const dashboard = source("../components/parent/ParentDashboard.tsx");
  assert.doesNotMatch(dashboard, /BrandMark/);
  assert.doesNotMatch(dashboard, /Recent activity/);
  assert.doesNotMatch(dashboard, /This week/);
  assert.doesNotMatch(dashboard, /Needs attention/);
  assert.doesNotMatch(dashboard, /Next step/);
  assert.match(dashboard, /parentChats/);
  assert.match(dashboard, /parentProgress/);
  const settings = source("../components/parent/ParentSettings.tsx");
  assert.doesNotMatch(settings, /BrandMark/);
  const home = source("../app/parent/[parentId]/page.tsx");
  assert.match(home, /learners\.length === 0\) redirect\(parentSettings/);
  assert.doesNotMatch(home, /\/dashboard/);
  const admin = source("../components/ViewKcChats.tsx");
  assert.match(admin, /AdminFrame/);
  assert.doesNotMatch(admin, /ParentFrame/);
  const child = source("../app/kc-progress/page.tsx");
  assert.doesNotMatch(child, /ParentFrame/);
});

test("the dashboard is child boxes and two links, and the child menu matches the bar", () => {
  const dashboard = source("../components/parent/ParentDashboard.tsx");
  assert.match(dashboard, /parent-work-head/);
  assert.match(dashboard, /<h1>Dashboard<\/h1>/);
  assert.match(dashboard, /aria-label="Your children"/);
  assert.match(dashboard, /progress-card\$\{on \? " is-selected" : ""\}/);
  assert.match(dashboard, /aria-pressed=\{on\}/);
  assert.match(dashboard, /onClick=\{\(\) => setPickedId\(child\.id\)\}/);
  assert.match(dashboard, /onStudentChange=\{setPickedId\}/);
  assert.match(dashboard, /learners\.length === 1 \? learners\[0\]\.id : null/);
  assert.match(dashboard, /className="parent-choice"/);
  assert.match(dashboard, /parentChats\(parent\.id, picked\.id\)/);
  assert.match(dashboard, /parentProgress\(parent\.id, picked\.id\)/);
  assert.match(dashboard, /Choose a child first/);
  assert.doesNotMatch(dashboard, /ProgressTotals|ProgressRecommend|parent-board-card|learn-child-grid/);
  const frame = source("../components/parent/ParentFrame.tsx");
  assert.match(frame, /aria-label="Child"/);
  assert.match(frame, /parentChildHref/);
  const css = source("../app/globals.css");
  const marker = ".parent-frame .ds-admin-bar .parent-child-menu select";
  const selectAt = css.indexOf(`${marker} {`);
  assert.ok(selectAt >= 0);
  const selectRule = css.slice(selectAt, css.indexOf("}", selectAt));
  for (const bit of [
    "appearance: none",
    "min-height: 36px",
    "padding: 7px 32px 7px 14px",
    "border-radius: 9px",
    "color: #f8fafc",
  ]) {
    assert.ok(selectRule.includes(bit), bit);
  }
  const optionAt = css.indexOf(`${marker} option`);
  assert.ok(optionAt >= 0);
  const optionRule = css.slice(optionAt, css.indexOf("}", optionAt));
  assert.ok(optionRule.includes("color: #0f172a"));
});

test("the parent portal is on the documentation list", () => {
  const list = source("../app/documentation/page.tsx");
  assert.match(list, /\/documentation\/parent-portal/);
  const page = source("../app/documentation/parent-portal/page.tsx");
  assert.match(page, /There is no login yet/);
});

function course(extra: Partial<ParentCourse> = {}): ParentCourse {
  return {
    id: "c1",
    title: "Fractions",
    description: "",
    audience: "9-11",
    lesson_count: 0,
    status: "draft",
    published_at: null,
    created_at: "2026-12-03T15:00:00+00:00",
    updated_at: "2026-12-03T19:14:00+00:00",
    can_delete: true,
    delete_blocked: "",
    ...extra,
  };
}

test("Course Library sits after Courses and does not follow the child", () => {
  assert.equal(parentCourses(id), `/parent/${id}/courses`);
  assert.equal(parentLibrary(id), `/parent/${id}/library`);
  assert.equal(parentLibraryCourse(id, child), `/parent/${id}/library/${child}`);
  const noChild = parentTabs(id);
  assert.deepEqual(
    noChild.map((tab) => tab.id),
    ["home", "chats", "progress", "courses", "library", "settings"],
  );
  assert.deepEqual(
    noChild.map((tab) => tab.label),
    ["Dashboard", "Chats", "Progress", "Courses", "Course Library", "Settings"],
  );
  assert.deepEqual(
    noChild.map((tab) => tab.href),
    [parentHome(id), null, null, parentCourses(id), parentLibrary(id), parentSettings(id)],
  );
  const withChild = parentTabs(id, ` ${child} `);
  assert.equal(withChild[1].href, parentChats(id, child));
  assert.equal(withChild[2].href, parentProgress(id, child));
  assert.equal(withChild[3].href, parentCourses(id));
  assert.equal(withChild[4].href, parentLibrary(id));
  // Choosing a child on Courses or Course Library stays on that page.
  assert.equal(parentChildHref("courses", id, child), null);
  assert.equal(parentChildHref("library", id, child), null);
});

test("the parent bar has Course Library and Courses still lists only this parent's courses", () => {
  const courses = source("../components/parent/ParentCourses.tsx");
  assert.match(courses, /\/parents\/\$\{parent\.id\}\/courses/);
  assert.doesNotMatch(courses, /\/library/);
  const coursePage = source("../app/parent/[parentId]/courses/page.tsx");
  assert.match(coursePage, /\/parents\/\$\{parentId\}\/courses/);
  assert.doesNotMatch(coursePage, /\/library/);
  const library = source("../components/parent/ParentLibrary.tsx");
  assert.match(library, /current="library"/);
  assert.match(library, /Course Library/);
  const libraryPage = source("../app/parent/[parentId]/library/page.tsx");
  assert.match(libraryPage, /\/parents\/\$\{parentId\}\/library/);
  const detail = source("../components/parent/ParentLibraryCourse.tsx");
  assert.match(detail, /current="library"/);
  assert.match(detail, /Assign to a child/);
  assert.match(detail, /Coming later/);
  assert.match(detail, /disabled/);
});

test("the parent bar is built from parentTabs and the Courses page marks its tab", () => {
  const frame = source("../components/parent/ParentFrame.tsx");
  assert.match(frame, /parentTabs\(parentId, childId\)/);
  const page = source("../components/parent/ParentCourses.tsx");
  assert.match(page, /current="courses"/);
  const route = source("../app/parent/[parentId]/courses/page.tsx");
  assert.match(route, /\/parents\/\$\{parentId\}\/courses/);
});

test("the Courses page calls no model", () => {
  for (const path of ["../components/parent/ParentCourses.tsx", "../app/parent/[parentId]/courses/page.tsx"]) {
    const text = source(path);
    assert.doesNotMatch(text, /@ai-sdk|from "ai"|\/api\/kc\//, path);
  }
});

test("a new course takes the child's age band, or 9-11 when it is not one the creator accepts", () => {
  assert.equal(parentCourseAges("6-8"), "6-8");
  assert.equal(parentCourseAges(" 15-17 "), "15-17");
  assert.equal(parentCourseAges("3-5"), "9-11");
  assert.equal(parentCourseAges(""), "9-11");
  assert.equal(parentCourseAges(null), "9-11");
  assert.equal(parentCourseAges(undefined), "9-11");
});

test("drafts and published courses are split and keep the server order", () => {
  const rows = [
    course({ id: "d2" }),
    course({ id: "d1" }),
    course({ id: "p1", status: "published", published_at: "2026-11-28T15:00:00+00:00", can_delete: false }),
  ];
  const { drafts, published } = splitParentCourses(rows);
  assert.deepEqual(
    drafts.map((item) => item.id),
    ["d2", "d1"],
  );
  assert.deepEqual(
    published.map((item) => item.id),
    ["p1"],
  );
  assert.deepEqual(splitParentCourses([]), { drafts: [], published: [] });
});

test("the course line says lessons, ages, and the day in words", () => {
  assert.equal(lessonCountLabel(0), "No lessons yet");
  assert.equal(lessonCountLabel(1), "1 lesson");
  assert.equal(lessonCountLabel(8), "8 lessons");
  assert.equal(parentCourseLine(course()), "No lessons yet · ages 9-11 · saved Dec 3");
  assert.equal(
    parentCourseLine(
      course({ status: "published", lesson_count: 8, published_at: "2026-11-28T15:00:00+00:00", can_delete: false }),
    ),
    "8 lessons · ages 9-11 · published Nov 28",
  );
  assert.equal(
    parentCourseLine(course({ status: "published", lesson_count: 1, published_at: null })),
    "1 lesson · ages 9-11",
  );
});

test("the day is read in the household zone, not the machine's", () => {
  // 03:30 UTC on Dec 4 is still Dec 3 in New York.
  assert.equal(parentCourseDay("2026-12-04T03:30:00+00:00"), "Dec 3");
  assert.equal(parentCourseDay("2026-12-04T05:30:00+00:00"), "Dec 4");
  assert.equal(parentCourseDay(null), "");
  assert.equal(parentCourseDay("not a date"), "");
});

test("a draft that cannot be deleted says why", () => {
  assert.equal(parentDraftNote(course()), "");
  assert.equal(
    parentDraftNote(course({ can_delete: false, delete_blocked: "A child has started this course, so it cannot be deleted." })),
    "A child has started this course, so it cannot be deleted.",
  );
  assert.equal(
    parentDraftNote(
      course({
        can_delete: false,
        published_at: "2026-11-28T15:00:00+00:00",
        delete_blocked: "This course has been published, so it cannot be deleted here.",
      }),
    ),
    "Published Nov 28. A later edit took it off the children's list until it is published again.",
  );
  assert.equal(parentDraftNote(course({ status: "published", can_delete: false, delete_blocked: "x" })), "");
});
