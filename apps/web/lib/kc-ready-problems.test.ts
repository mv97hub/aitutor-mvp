import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

import { groupReadyProblems, groupsFromReadiness } from "./kc-ready-problems.ts";

const COURSE = "924cc39b-2b75-45b5-ad81-c3e789431f2b";
const LESSONS = [
  { id: "873b5452-144b-44d9-ad8d-a64a9cd9ab9f", title: "Epic, Tradition, and Retelling" },
  { id: "2360d0b6-029d-4ede-a963-64fd0ce2fdb5", title: "The Ramayana's Story Arc" },
];

test("Mark ready problems group by lesson and link to that editor", () => {
  const grouped = groupReadyProblems(
    COURSE,
    [
      "Epic, Tradition, and Retelling: The big question must be 8 to 200 characters.",
      "Epic, Tradition, and Retelling: A lesson needs one or two curiosity hooks.",
      "The Ramayana's Story Arc: A lesson needs 3 to 5 must-have goals.",
      "Outcome o1 is not served by any must-have goal.",
    ],
    LESSONS,
  );
  assert.equal(grouped.lessons.length, 2);
  assert.equal(grouped.lessons[0]?.href, `/kc-studio?course=${COURSE}&kc=${LESSONS[0].id}`);
  assert.deepEqual(grouped.lessons[0]?.problems, [
    "The big question must be 8 to 200 characters.",
    "A lesson needs one or two curiosity hooks.",
  ]);
  assert.deepEqual(grouped.course, ["Outcome o1 is not served by any must-have goal."]);
});

test("readiness groups keep the lesson editor link", () => {
  const grouped = groupsFromReadiness(COURSE, {
    lessons: [
      {
        id: LESSONS[0].id,
        title: LESSONS[0].title,
        problems: ["The lesson needs its fixed check."],
      },
      { id: LESSONS[1].id, title: LESSONS[1].title, problems: [] },
    ],
    course: ["A goals course needs three to six outcomes."],
  });
  assert.equal(grouped.lessons.length, 1);
  assert.equal(grouped.lessons[0]?.href.includes(LESSONS[0].id), true);
  assert.deepEqual(grouped.course, ["A goals course needs three to six outcomes."]);
});

test("the course page shows grouped ready problems instead of one joined banner", () => {
  const studio = readFileSync(new URL("../components/KcStudio.tsx", import.meta.url), "utf8");
  const page = readFileSync(new URL("../app/kc-studio/page.tsx", import.meta.url), "utf8");
  const actions = readFileSync(new URL("./kc-actions.ts", import.meta.url), "utf8");
  assert.match(studio, /KcReadyProblems/);
  assert.match(page, /ready=0|params.ready/);
  assert.match(page, /\/readiness/);
  assert.match(actions, /ready=0/);
});
