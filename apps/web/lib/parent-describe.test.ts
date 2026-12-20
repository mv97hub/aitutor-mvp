import assert from "node:assert/strict";
import test from "node:test";

import { audienceFromChild, briefIsStale, describeGreeting, describeResume } from "./parent-describe-view.ts";

const empty = {
  message: "",
  understood: false,
  phase: "",
  brief: "",
  questions: [] as string[],
  answers: [] as { question: string; answer: string }[],
  pipelineStage: "brief",
  description: "",
  syllabus: "",
};

test("opening the page resumes a read or a brief and leaves a failed call on the form", () => {
  assert.equal(describeResume(empty), "ask");
  assert.equal(describeResume({ ...empty, description: "Add fractions." }), "form");
  assert.equal(describeResume({ ...empty, message: "Rivers", phase: "reading" }), "read");
  assert.equal(describeResume({ ...empty, message: "Rivers", understood: true, phase: "briefing" }), "brief");
  assert.equal(describeResume({ ...empty, message: "Rivers", phase: "form" }), "form");
  assert.equal(
    describeResume({ ...empty, understood: true, phase: "form", description: "Explain rain." }),
    "form",
  );
  const brief = "A course about the water cycle for ages nine to eleven, with rivers as the example.";
  assert.equal(
    describeResume({ ...empty, brief, questions: ["Which river?"], pipelineStage: "questions" }),
    "questions",
  );
  assert.equal(
    describeResume({
      ...empty,
      brief,
      questions: ["Which river?"],
      answers: [{ question: "Which river?", answer: "The Thames" }],
    }),
    "ready",
  );
  assert.equal(describeResume({ ...empty, brief, pipelineStage: "standards" }), "standards");
  assert.equal(describeResume({ ...empty, brief, pipelineStage: "blueprint" }), "ready");
});

test("the age band comes from the child, and a brief goes stale when the wording changes", () => {
  assert.deepEqual(audienceFromChild("12-14", "9-11"), { audience: "12-14", fromProfile: true });
  assert.deepEqual(audienceFromChild("adult", "12-14"), { audience: "12-14", fromProfile: false });
  assert.deepEqual(audienceFromChild("", "nope"), { audience: "9-11", fromProfile: false });
  const card = { title: "Rivers", goal: "Explain the water cycle.", audience: "9-11", interests: "boats" };
  const current = { title: "Rivers", goal: "Explain the water cycle.", audience: "9-11", interests: "boats" };
  assert.equal(briefIsStale("A long enough brief for the course.", card, current), false);
  assert.equal(briefIsStale("A long enough brief for the course.", card, { ...current, title: "Rain" }), true);
  assert.equal(briefIsStale("", card, { ...current, title: "Rain" }), false);
  assert.equal(
    briefIsStale("A long enough brief.", { title: "", goal: "", audience: "", interests: "" }, current),
    false,
  );
  assert.match(describeGreeting("Sam"), /What should Sam be able to do at the end/);
  assert.match(describeGreeting(""), /What should your child be able to do at the end/);
  assert.doesNotMatch(describeGreeting("Sam"), /\.env/);
});
