import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

import { checksPassed, publishGap } from "./parent-publish.ts";

function source(path: string): string {
  return readFileSync(new URL(path, import.meta.url), "utf8");
}

test("a publish gap names the lesson in plain words", () => {
  assert.deepEqual(publishGap("The river: no outline"), {
    title: "The river",
    sentence: "This lesson needs an outline.",
  });
  assert.deepEqual(publishGap("The river: placeholder text"), {
    title: "The river",
    sentence: "This lesson still has placeholder text.",
  });
  assert.equal(publishGap("The course has no components.").sentence, "Add a lesson before publishing.");
  assert.equal(checksPassed(["Missing ideas: Looks good.", "Reading level: Needs a look."]), 1);
  assert.equal(checksPassed(["Repeated ideas: Fixed."]), 1);
});

test("the publish step and the documentation page are in the app", () => {
  const review = source("../components/parent/builder/ParentReview.tsx");
  const refine = review.indexOf("Refine with AI");
  const checks = review.indexOf(">Course checks<");
  assert.ok(refine !== -1 && checks !== -1 && refine < checks);
  assert.match(review, /Publish course/);
  assert.match(review, /Everyone/);
  assert.match(review, /Only my children/);
  assert.match(review, /Made by/);
  assert.match(review, /Fix this lesson/);
  assert.match(review, /\/parents\/\$\{parentId\}\/courses\/\$\{courseId\}\/publish/);
  assert.doesNotMatch(review, /from "ai"|@ai-sdk/);
  const home = source("../components/learn/ChildHome.tsx");
  assert.match(home, /Made by /);
  assert.match(home, /course\.is_new/);
  const index = source("../app/documentation/page.tsx");
  assert.match(index, /\/documentation\/parent-course-builder/);
  const page = source("../app/documentation/parent-course-builder/page.tsx");
  assert.match(page, /Start a new course/);
  assert.match(page, /Made by/);
  assert.match(page, /published again/);
});
