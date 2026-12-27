import assert from "node:assert/strict";
import test from "node:test";

import { lessonDiagramCaption, readLessonDiagram } from "./lesson-diagram.ts";
import {
  adasLayout,
  distanceToPpc,
  marketLayout,
  pointOnSegment,
  ppcEnds,
  ppcOnCurve,
  ppcPoint,
  ppcRadius,
  xOnSegment,
} from "./lesson-diagram-geometry.ts";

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
  assert.equal(
    readLessonDiagram({
      kind: "map",
      map_id: "m1",
      title: "Pre-1914 Europe",
      outline: "europe-1914",
      places: [
        { id: "german-empire", label: "German Empire", x: 48, y: 38 },
        { id: "austria-hungary", label: "Austria-Hungary", x: 56, y: 50 },
      ],
      routes: [],
      highlight_places: ["austria-hungary"],
      highlight_routes: [],
      caption: "Pre-1914 political labels.",
    })?.kind,
    "map",
  );
  assert.equal(readLessonDiagram(null), null);
  assert.equal(
    readLessonDiagram({
      kind: "map",
      map_id: "m2",
      title: "Japan",
      outline: "crop-japan",
      places: [
        { id: "tokyo", label: "Tokyo", x: 62, y: 58 },
        { id: "kyoto", label: "Kyoto", x: 48, y: 62 },
      ],
      routes: [],
      highlight_places: [],
      highlight_routes: [],
      caption: "Japan from Natural Earth.",
    })?.outline,
    "crop-japan",
  );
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

test("each market shift moves the named curve in that direction", () => {
  const sampleY = 98;
  for (const shift of ["supply_left", "supply_right", "demand_left", "demand_right"] as const) {
    const layout = marketLayout(shift);
    const base = shift.startsWith("supply") ? layout.supplyBase : layout.demandBase;
    const moved = shift.startsWith("supply") ? layout.supply : layout.demand;
    const before = xOnSegment(base, sampleY);
    const after = xOnSegment(moved, sampleY);
    if (shift.endsWith("_right")) assert.ok(after > before + 8, `${shift} must move right`);
    else assert.ok(after < before - 8, `${shift} must move left`);
    assert.equal(pointOnSegment(layout.equilibrium, layout.supply), true);
    assert.equal(pointOnSegment(layout.equilibrium, layout.demand), true);
  }
  const plain = marketLayout("none");
  assert.equal(pointOnSegment(plain.equilibrium, plain.supply), true);
  assert.equal(pointOnSegment(plain.equilibrium, plain.demand), true);
});

test("unshifted AD AS curves meet, and each named shift moves that curve", () => {
  const plain = adasLayout("none");
  assert.equal(pointOnSegment(plain.meet, plain.ad), true);
  assert.equal(pointOnSegment(plain.meet, plain.sras), true);
  assert.equal(Math.abs(plain.lrasX - plain.meet.x) < 0.01, true);
  assert.equal(Math.abs(plain.shortRun.x - plain.meet.x) < 0.01, true);
  assert.equal(Math.abs(plain.shortRun.y - plain.meet.y) < 0.01, true);

  const sampleY = 98;
  for (const shift of ["ad_left", "ad_right", "sras_left", "sras_right"] as const) {
    const layout = adasLayout(shift);
    const base = shift.startsWith("ad") ? layout.adBase : layout.srasBase;
    const moved = shift.startsWith("ad") ? layout.ad : layout.sras;
    const before = xOnSegment(base, sampleY);
    const after = xOnSegment(moved, sampleY);
    if (shift.endsWith("_right")) assert.ok(after > before + 8, `${shift} must move right`);
    else assert.ok(after < before - 8, `${shift} must move left`);
    assert.equal(pointOnSegment(layout.shortRun, layout.ad), true);
    assert.equal(pointOnSegment(layout.shortRun, layout.sras), true);
  }
  assert.ok(adasLayout("lras_right").lrasX > adasLayout("none").lrasX);
  assert.ok(adasLayout("lras_left").lrasX < adasLayout("none").lrasX);
});

test("PPC places A on the curve, B inside, C outside, and an outward shift moves out", () => {
  const ends = ppcEnds("none");
  const a = ppcPoint("on", "bowed", 0);
  const b = ppcPoint("inside", "bowed", 0);
  const c = ppcPoint("outside", "bowed", 0);
  assert.ok(distanceToPpc(a, "bowed", ends) < 0.4);
  assert.ok(distanceToPpc(b, "bowed", ends) > 12);
  assert.ok(distanceToPpc(c, "bowed", ends) > 12);
  assert.ok(ppcRadius(b) < ppcRadius(ppcOnCurve("bowed", ends, 0.42)) - 8);
  assert.ok(ppcRadius(c) > ppcRadius(ppcOnCurve("bowed", ends, 0.42)) + 8);
  const outward = ppcEnds("out");
  assert.ok(outward.right > ends.right);
  assert.ok(outward.top < ends.top);
  assert.ok(ppcOnCurve("bowed", outward, 0.5).x > ppcOnCurve("bowed", ends, 0.5).x);
});
