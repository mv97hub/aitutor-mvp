import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

import { parentBuilder } from "./parent.ts";
import {
  NO_KEY_BANNER,
  PASTE_CHAR_LIMIT,
  PASTE_TOPIC_LIMIT,
  builderModelChoice,
  openingStep,
  modelMenuNote,
  syllabusCount,
  syllabusCountLabel,
  thinLessonWarnings,
} from "./parent-builder.ts";

const both = { openai: true, openrouter: true };
const openaiOnly = { openai: true, openrouter: false };
const routerOnly = { openai: false, openrouter: true };
const none = { openai: false, openrouter: false };

function source(path: string): string {
  return readFileSync(new URL(path, import.meta.url), "utf8");
}

test("a saved draft opens on its step, and an unknown step opens on Describe", () => {
  assert.equal(openingStep("describe"), "describe");
  assert.equal(openingStep("shape"), "shape");
  assert.equal(openingStep("outline"), "outline");
  assert.equal(openingStep("build"), "build");
  assert.equal(openingStep("review"), "review");
  assert.equal(openingStep(""), "describe");
  assert.equal(openingStep("publish"), "describe");
  assert.equal(openingStep(null), "describe");
  assert.equal(openingStep(undefined), "describe");
});

test("the syllabus paste is counted in the browser", () => {
  assert.deepEqual(syllabusCount(""), {
    units: 0,
    topics: 0,
    characters: 0,
    overTopics: false,
    overCharacters: false,
  });
  assert.equal(syllabusCountLabel(syllabusCount("")), "No topics yet.");
  const pasted = syllabusCount("Unit 1: Meaning\n- Parts of a whole\n- Fractions on a number line\nUnit 2: Adding\n- Same denominator");
  assert.equal(pasted.units, 2);
  assert.equal(pasted.topics, 3);
  assert.equal(pasted.overTopics, false);
  assert.equal(syllabusCountLabel(pasted), "2 units · 3 topics");
  const topics = Array.from({ length: PASTE_TOPIC_LIMIT + 1 }, (_, index) => `- Topic ${index + 1}`).join("\n");
  const over = syllabusCount(topics);
  assert.equal(over.topics, PASTE_TOPIC_LIMIT + 1);
  assert.equal(over.units, 0);
  assert.equal(over.overTopics, true);
  assert.match(syllabusCountLabel(over), new RegExp(`${PASTE_TOPIC_LIMIT} topics`));
  const huge = syllabusCount("a".repeat(PASTE_CHAR_LIMIT + 1));
  assert.equal(huge.overCharacters, true);
  assert.match(syllabusCountLabel(huge), /100,000 characters/);
});

test("the model follows the keys, and GPT-6 Luna stays the default", () => {
  assert.deepEqual(builderModelChoice(null, both), { model: "gpt-6-luna", note: "" });
  assert.deepEqual(builderModelChoice("gpt-4o-mini", both), { model: "gpt-4o-mini", note: "" });
  assert.deepEqual(builderModelChoice("~deepseek/deepseek-flash-latest", both), {
    model: "~deepseek/deepseek-flash-latest",
    note: "",
  });
  assert.deepEqual(builderModelChoice(null, openaiOnly), { model: "gpt-6-luna", note: "" });
  assert.deepEqual(builderModelChoice("gpt-4o", openaiOnly), { model: "gpt-4o", note: "" });
  const onlyRouter = builderModelChoice("gpt-4.1", routerOnly);
  assert.equal(onlyRouter.model, "~deepseek/deepseek-flash-latest");
  assert.match(onlyRouter.note, /gpt-4.1 is not set up/);
  const missingRouter = builderModelChoice("~deepseek/deepseek-flash-latest", openaiOnly);
  assert.equal(missingRouter.model, "gpt-6-luna");
  assert.match(missingRouter.note, /not set up, so this course uses GPT-6 Luna/);
  assert.deepEqual(builderModelChoice("gpt-9", both), { model: "gpt-6-luna", note: "" });
  assert.deepEqual(builderModelChoice("gpt-4.1", none), { model: null, note: "" });
  const fallback = builderModelChoice("gpt-4.1", routerOnly).model ?? "";
  assert.match(modelMenuNote("gpt-4.1", fallback, routerOnly), /gpt-4.1 is not set up/);
  assert.equal(modelMenuNote(fallback, fallback, routerOnly), "");
  assert.equal(modelMenuNote("gpt-4.1", "gpt-4.1", both), "");
  assert.match(NO_KEY_BANNER, /not switched on yet/);
  assert.doesNotMatch(NO_KEY_BANNER, /\.env/);
});

test("switching activity types warns when a lesson would be left thin", () => {
  assert.deepEqual(thinLessonWarnings(["curiosity", "explanation", "worked_example", "spot_the_flaw", "mcq", "case_study", "teach_back", "socratic", "retrieval_check", "passage_ela"]), []);
  const one = thinLessonWarnings(["teach_back"]);
  assert.ok(one.some((line) => line.includes("weighing ideas") && line.includes("only one")));
  assert.ok(one.some((line) => line.includes("how-to skill") && line.includes("none")));
});

test("the builder page calls no model except describe, the outline, the build, and a lesson rewrite", () => {
  assert.equal(parentBuilder("p", "c"), "/parent/p/courses/c");
  for (const path of [
    "../components/parent/builder/ParentBuilder.tsx",
    "../components/parent/builder/DescribeChat.tsx",
    "../components/parent/builder/ParentOutline.tsx",
    "../components/parent/builder/ParentBuild.tsx",
    "../components/parent/builder/ParentReview.tsx",
    "../app/parent/[parentId]/courses/[courseId]/page.tsx",
  ]) {
    const text = source(path);
    assert.doesNotMatch(text, /@ai-sdk|from "ai"/, path);
  }
  const page = source("../app/parent/[parentId]/courses/[courseId]/page.tsx");
  const shell = source("../components/parent/builder/ParentBuilder.tsx");
  assert.doesNotMatch(page, /\/api\/kc\//);
  assert.doesNotMatch(shell, /\/api\/kc\//);
  const chat = source("../components/parent/builder/DescribeChat.tsx");
  assert.match(chat, /parent-describe/);
  assert.match(chat, /writeParentBrief/);
  assert.doesNotMatch(chat, /stage: "blueprint"|stage: "unit"|stage: "review"/);
  const outline = source("../components/parent/builder/ParentOutline.tsx");
  assert.match(outline, /outline_only: true/);
  assert.match(outline, /stage: "blueprint"/);
  assert.match(outline, /LessonGoals/);
  assert.doesNotMatch(outline, /By the end/);
  assert.match(outline, /Loading the outline/);
  assert.match(outline, /outlineWaitNote/);
  assert.match(outline, /parent-outline-wait/);
  assert.doesNotMatch(outline, /stage: "unit"|stage: "review"/);
  const build = source("../components/parent/builder/ParentBuild.tsx");
  assert.match(build, /action: "server-build"/);
  assert.doesNotMatch(build, /from "ai"|@ai-sdk/);
  assert.doesNotMatch(build, /stage: "blueprint"/);
  const serverBuild = source("./parent-server-build.ts");
  assert.match(serverBuild, /stage === "unit"/);
  assert.match(serverBuild, /stage === "review"/);
  assert.match(serverBuild, /parent-build\/lesson/);
  assert.doesNotMatch(serverBuild, /request\.signal/);
  assert.doesNotMatch(serverBuild, /stage: "blueprint"/);
  const review = source("../components/parent/builder/ParentReview.tsx");
  assert.match(review, /ParentGoalsReview/);
  assert.doesNotMatch(review, /lesson-type/);
  assert.doesNotMatch(review, /stage: "blueprint"/);
  const goals = source("../components/parent/builder/ParentGoalsReview.tsx");
  assert.match(goals, /Finish depth/);
  assert.match(goals, /Add an outcome/);
  assert.doesNotMatch(goals, /Course outcomes/);
  assert.match(shell, /This course is published and completed/);
  assert.match(shell, /parent-builder-done/);
  assert.doesNotMatch(shell, /An edit on this step is checked/);
  assert.match(shell, /aria-label="Course builder"/);
  assert.match(shell, /aria-current=\{on \? "step" : undefined\}/);
  assert.match(shell, /Step \{stepIndex/);
});
