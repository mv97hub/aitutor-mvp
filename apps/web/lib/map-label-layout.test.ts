import assert from "node:assert/strict";
import test from "node:test";

import { MAP_VIEW_HEIGHT, MAP_VIEW_WIDTH, mapLabelsOverlap, placeMapLabels } from "./map-label-layout.ts";

const pre1914 = [
  { id: "german-empire", label: "German Empire", x: 55, y: 31 },
  { id: "austria-hungary", label: "Austria-Hungary", x: 61, y: 47 },
  { id: "south-slavs", label: "South Slavs", x: 64, y: 64 },
  { id: "serbia", label: "Serbia", x: 68, y: 60 },
];

test("pre-1914 place labels stay apart and inside the map", () => {
  const labels = placeMapLabels(pre1914);
  assert.equal(labels.length, 4);
  assert.equal(mapLabelsOverlap(labels), false);
  for (const label of labels) {
    assert.ok(label.box.left >= 0);
    assert.ok(label.box.top >= 0);
    assert.ok(label.box.right <= MAP_VIEW_WIDTH);
    assert.ok(label.box.bottom <= MAP_VIEW_HEIGHT);
    assert.ok(label.lines.join(" ").length > 0);
  }
  const south = labels.find((label) => label.id === "south-slavs");
  const serbia = labels.find((label) => label.id === "serbia");
  assert.ok(south && serbia);
  assert.equal(
    south.box.left < serbia.box.right && south.box.right > serbia.box.left && south.box.top < serbia.box.bottom && south.box.bottom > serbia.box.top,
    false,
  );
});

test("creator preview labels for nearby places do not overlap", () => {
  const labels = placeMapLabels([
    { id: "vienna", label: "Vienna", x: 52, y: 48 },
    { id: "belgrade", label: "Belgrade", x: 58, y: 64 },
    { id: "place-3", label: "Place 3", x: 50, y: 50 },
  ]);
  assert.equal(mapLabelsOverlap(labels), false);
});
