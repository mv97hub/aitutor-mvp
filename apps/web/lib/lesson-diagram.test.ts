import assert from "node:assert/strict";
import test from "node:test";

import { lessonDiagramCaption, readLessonDiagram } from "./lesson-diagram.ts";

const boxes = { kind: "boxes", layout: "cycle", labels: ["Evaporation", "Condensation", "Rain"] };
const compare = {
  kind: "compare",
  left_title: "Epic",
  right_title: "Retelling",
  rows: [
    { left: "One long poem", right: "Many later versions" },
    { left: "Shared tradition", right: "A new telling" },
  ],
};

test("a clean boxes or compare figure is kept", () => {
  assert.deepEqual(readLessonDiagram(boxes), boxes);
  assert.deepEqual(readLessonDiagram(compare), compare);
  assert.match(lessonDiagramCaption(boxes), /Cycle: Evaporation/);
  assert.match(lessonDiagramCaption(compare), /Epic compared with Retelling/);
});

test("markup, unknown kinds, and short figures are dropped", () => {
  assert.equal(readLessonDiagram({ ...boxes, labels: ["Only one"] }), null);
  assert.equal(readLessonDiagram({ ...boxes, labels: ["<b>Rain</b>", "Clouds"] }), null);
  assert.equal(readLessonDiagram({ kind: "triangle" }), null);
  assert.equal(readLessonDiagram({ kind: "svg", markup: "<svg></svg>" }), null);
  assert.equal(readLessonDiagram(null), null);
});
