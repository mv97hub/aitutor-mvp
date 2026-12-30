import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

import {
  completionCopy,
  finishedLabel,
  activityLabel,
  lessonMeta,
  libraryApiPath,
  libraryFiltersOn,
  libraryRange,
  makerLine,
  ratingCopy,
  ratingLabel,
  starWords,
  unitHeading,
  type LibraryCourse,
} from "./parent-library.ts";

const id = "11111111-2222-3333-4444-555555555555";

function source(path: string): string {
  return readFileSync(new URL(path, import.meta.url), "utf8");
}

function course(extra: Partial<LibraryCourse> = {}): LibraryCourse {
  return {
    id: "c1",
    title: "Fractions",
    audience: "9-11",
    lesson_count: 8,
    maker_name: "Sam",
    yours: false,
    rating_average: null,
    rating_count: null,
    starts: null,
    finished: null,
    ...extra,
  };
}

test("the library query keeps ages in band order and omits the defaults", () => {
  assert.equal(
    libraryApiPath(id, { q: "", audiences: [], maker: "", sort: "title", minRating: 0, page: 1 }),
    `/parents/${id}/library`,
  );
  const path = libraryApiPath(id, {
    q: " volcano ",
    audiences: ["15-17", "6-8"],
    maker: "kinder",
    sort: "newest",
    minRating: 0,
    page: 2,
  });
  assert.equal(
    path,
    `/parents/${id}/library?q=volcano&audience=6-8&audience=15-17&maker=kinder&sort=newest&page=2`,
  );
  assert.equal(libraryFiltersOn({ q: " ", audiences: [], maker: "", sort: "title", minRating: 0 }), false);
  assert.equal(libraryFiltersOn({ q: "volcano", audiences: [], maker: "", sort: "title", minRating: 0 }), true);
  assert.equal(libraryFiltersOn({ q: "", audiences: ["9-11"], maker: "", sort: "title", minRating: 0 }), true);
  assert.equal(
    libraryApiPath(id, { q: "", audiences: [], maker: "", sort: "finished", minRating: 0, page: 1 }),
    `/parents/${id}/library?sort=finished`,
  );
  assert.equal(libraryFiltersOn({ q: "", audiences: [], maker: "", sort: "finished", minRating: 0 }), true);
  assert.equal(
    libraryApiPath(id, { q: "", audiences: [], maker: "", sort: "rating", minRating: 4, page: 1 }),
    `/parents/${id}/library?sort=rating&min_rating=4`,
  );
  assert.equal(libraryFiltersOn({ q: "", audiences: [], maker: "", sort: "rating", minRating: 0 }), true);
  assert.equal(libraryFiltersOn({ q: "", audiences: [], maker: "", sort: "title", minRating: 4 }), true);
});

test("the page line counts fifty rows", () => {
  assert.equal(libraryRange(1, 50, 186), "Showing 1–50 of 186");
  assert.equal(libraryRange(2, 50, 186), "Showing 51–100 of 186");
  assert.equal(libraryRange(4, 50, 186), "Showing 151–186 of 186");
  assert.equal(libraryRange(1, 50, 0), "Showing 0 of 0");
});

test("an empty rating or finish is a dash, and a count stays a count under ten starts", () => {
  assert.deepEqual(ratingLabel(course()), { kind: "dash" });
  assert.deepEqual(ratingLabel(course({ rating_average: 4.62, rating_count: 18 })), {
    kind: "score",
    average: "4.6",
    count: 18,
  });
  assert.deepEqual(finishedLabel(course()), { kind: "dash" });
  assert.deepEqual(finishedLabel(course({ starts: 0, finished: 0 })), { kind: "dash" });
  assert.deepEqual(finishedLabel(course({ starts: 4, finished: 3 })), { kind: "text", text: "3 of 4" });
  assert.deepEqual(finishedLabel(course({ starts: 25, finished: 18 })), { kind: "text", text: "72%" });
});

test("the course page says no one has started, a count, or a percent", () => {
  assert.equal(completionCopy(0, null, "No one has started this yet.").detail, "No one has started this yet.");
  assert.equal(completionCopy(4, null, "").headline, "—");
  assert.equal(completionCopy(4, 3, "3 of 4 starts finished").detail, "3 of 4 starts finished");
  const many = completionCopy(25, 18, "72% of starts finished");
  assert.equal(many.headline, "72%");
  assert.match(many.note, /18 of 25/);
  assert.match(many.note, /not a score/);
  assert.equal(ratingCopy(null, null).empty, true);
  assert.equal(ratingCopy(null, null).detail, "Not yet rated");
  assert.equal(ratingCopy(4.6, 18).detail, "from 18 parents");
  assert.equal(ratingCopy(4.6, 1).detail, "from 1 parent");
  assert.equal(starWords(null), "Choose 1 to 5");
  assert.equal(starWords(4), "4 of 5");
});

test("lessons use the parent words for the type and the activities", () => {
  assert.equal(lessonMeta("procedural_conceptual", 5), "How-to skill · 5 activities");
  assert.equal(lessonMeta("factual_terminological", 1), "Facts and words · 1 activity");
  assert.equal(lessonMeta("", 0), "No activities");
  assert.equal(lessonMeta("", 3), "3 activities");
  assert.equal(activityLabel("outcome", "Predict which ice cube melts first."), "Predict which ice cube melts first.");
  assert.equal(activityLabel("outcome"), "Learning goal");
  assert.equal(unitHeading(1, "What a fraction means"), "Unit 1 · What a fraction means");
  assert.equal(unitHeading(2, "Unit 2 · Already numbered"), "Unit 2 · Already numbered");
  assert.equal(unitHeading(1, "  "), "");
  assert.equal(makerLine({ included: true, maker_name: "Kinder Computers" }), "Included with Kinder Computers");
  assert.equal(makerLine({ included: false, maker_name: "Sam" }), "Made by Sam");
});

test("the library pages call no model", () => {
  for (const path of [
    "../components/parent/ParentLibrary.tsx",
    "../components/parent/ParentLibraryCourse.tsx",
    "../app/parent/[parentId]/library/page.tsx",
    "../app/parent/[parentId]/library/[courseId]/page.tsx",
  ]) {
    const text = source(path);
    assert.doesNotMatch(text, /@ai-sdk|from "ai"|openai|openrouter|\/api\/kc\//i, path);
  }
  const library = source("../components/parent/ParentLibrary.tsx");
  assert.match(library, /Most often finished/);
  assert.match(library, /4 and up/);
  assert.match(library, /No published courses yet/);
  assert.match(library, /Nothing matches/);
  assert.match(library, /Clear filters/);
  assert.match(library, /Build a course/);
  const detail = source("../components/parent/ParentLibraryCourse.tsx");
  assert.match(detail, /lessonTypeName|lessonMeta/);
  assert.match(detail, /activityLabel\(activity\.type, activity\.title\)/);
  assert.match(detail, /Edit this course/);
  assert.match(detail, /Your rating/);
  assert.match(detail, /RATE_AFTER_START/);
  assert.match(detail, /What other parents wrote/);
  assert.match(detail, /Assign to a child/);
  assert.match(detail, /disabled/);
  assert.doesNotMatch(detail, /upvotes_count/);
  const words = source("./parent-library.ts");
  assert.match(words, /You can rate this after one of your children starts it/);
  assert.match(words, /Not yet rated/);
});
