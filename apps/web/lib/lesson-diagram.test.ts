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
const timeline = {
  kind: "timeline",
  events: [
    { when: "June 1914", label: "Archduke shot" },
    { when: "July 1914", label: "Austria ultimatum" },
    { when: "August 1914", label: "War begins" },
  ],
};
const bars = {
  kind: "bars",
  bars: [
    { label: "Wheat", value: 4 },
    { label: "Rice", value: 7 },
  ],
};
const ppc = {
  kind: "ppc",
  x_label: "Consumer goods",
  y_label: "Capital goods",
  shape: "bowed",
  points: [
    { label: "A", role: "on" },
    { label: "B", role: "inside" },
    { label: "C", role: "outside" },
  ],
  shift: "out",
};
const market = {
  kind: "market",
  x_label: "Quantity",
  y_label: "Price",
  supply: "up",
  demand: "down",
  shift: "demand_right",
};
const adas = {
  kind: "adas",
  x_label: "Real output",
  y_label: "Price level",
  shift: "ad_right",
};

test("a clean boxes or compare figure is kept", () => {
  assert.deepEqual(readLessonDiagram(boxes), boxes);
  assert.deepEqual(readLessonDiagram(compare), compare);
  assert.match(lessonDiagramCaption(boxes), /Cycle: Evaporation/);
  assert.match(lessonDiagramCaption(compare), /Epic compared with Retelling/);
});

test("each new kind is kept and captioned", () => {
  assert.deepEqual(readLessonDiagram(timeline), timeline);
  assert.deepEqual(readLessonDiagram(bars), bars);
  assert.deepEqual(readLessonDiagram(ppc), ppc);
  assert.deepEqual(readLessonDiagram(market), market);
  assert.deepEqual(readLessonDiagram(adas), adas);
  assert.match(lessonDiagramCaption(timeline), /Timeline: June 1914/);
  assert.match(lessonDiagramCaption(bars), /Bars: Wheat 4/);
  assert.match(lessonDiagramCaption(ppc), /PPC of Capital goods and Consumer goods/);
  assert.match(lessonDiagramCaption(market), /Market of Price and Quantity/);
  assert.match(lessonDiagramCaption(adas), /AD AS of Price level and Real output/);
});

test("markup, unknown kinds, and short figures are dropped", () => {
  assert.equal(readLessonDiagram({ ...boxes, labels: ["Only one"] }), null);
  assert.equal(readLessonDiagram({ ...boxes, labels: ["<b>Rain</b>", "Clouds"] }), null);
  assert.equal(readLessonDiagram({ kind: "triangle" }), null);
  assert.equal(readLessonDiagram({ kind: "svg", markup: "<svg></svg>" }), null);
  assert.equal(readLessonDiagram({ kind: "flow" }), null);
  assert.equal(readLessonDiagram({ kind: "graph" }), null);
  assert.equal(readLessonDiagram({ kind: "map" }), null);
  assert.equal(readLessonDiagram(null), null);
});

test("a bad spec of each new kind is dropped", () => {
  assert.equal(readLessonDiagram({ ...timeline, events: timeline.events.slice(0, 2) }), null);
  assert.equal(
    readLessonDiagram({
      ...timeline,
      events: [{ when: "June 1914", label: "<b>Shot</b>" }, ...timeline.events.slice(1)],
    }),
    null,
  );
  assert.equal(readLessonDiagram({ ...bars, bars: [{ label: "Wheat", value: -2 }, { label: "Rice", value: 3 }] }), null);
  assert.equal(readLessonDiagram({ ...bars, bars: [{ label: "Wheat", value: 1 }, { label: "Rice", value: 40 }] }), null);
  assert.equal(readLessonDiagram({ ...ppc, shape: "wavy" }), null);
  assert.equal(readLessonDiagram({ ...ppc, extra: true }), null);
  assert.equal(readLessonDiagram({ ...market, supply: "down" }), null);
  assert.equal(readLessonDiagram({ ...adas, shift: "phillips" }), null);
  assert.equal(readLessonDiagram({ ...adas, y_label: "https://example.com" }), null);
});
