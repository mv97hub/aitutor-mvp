/** Place map labels so they stay inside the drawing and do not cover each other. */

export const MAP_VIEW_WIDTH = 320;
export const MAP_VIEW_HEIGHT = 220;

const FONT = 11;
const CHAR_WIDTH = 6.4;
const LINE_HEIGHT = 13;
const GAP = 2;
const EDGE = 3;

export type MapLabelInput = { id: string; label: string; x: number; y: number };

export type MapLabelBox = { left: number; top: number; right: number; bottom: number };

export type PlacedMapLabel = {
  id: string;
  lines: string[];
  x: number;
  y: number;
  anchor: "start" | "middle" | "end";
  box: MapLabelBox;
};

type Candidate = {
  x: number;
  y: number;
  anchor: PlacedMapLabel["anchor"];
};

export function mapLabelLines(text: string): string[] {
  const label = text.trim() || "Place";
  if (label.length <= 16) return [label];
  const cut = label.lastIndexOf(" ", 16);
  if (cut <= 0) return [label.slice(0, 16), label.slice(16)];
  return [label.slice(0, cut), label.slice(cut + 1)];
}

function labelWidth(lines: string[]): number {
  return Math.max(...lines.map((line) => line.length), 1) * CHAR_WIDTH + 2;
}

function labelHeight(lines: string[]): number {
  return lines.length * LINE_HEIGHT;
}

function boxFor(candidate: Candidate, lines: string[]): MapLabelBox {
  const width = labelWidth(lines);
  const height = labelHeight(lines);
  const left =
    candidate.anchor === "start"
      ? candidate.x
      : candidate.anchor === "end"
        ? candidate.x - width
        : candidate.x - width / 2;
  const top = candidate.y - FONT + 2;
  return { left, top, right: left + width, bottom: top + height };
}

function overlaps(a: MapLabelBox, b: MapLabelBox): boolean {
  return a.left < b.right + GAP && a.right + GAP > b.left && a.top < b.bottom + GAP && a.bottom + GAP > b.top;
}

function inside(box: MapLabelBox, width: number, height: number): boolean {
  return box.left >= EDGE && box.top >= EDGE && box.right <= width - EDGE && box.bottom <= height - EDGE;
}

function coversDot(box: MapLabelBox, x: number, y: number): boolean {
  const nearestX = Math.min(Math.max(x, box.left), box.right);
  const nearestY = Math.min(Math.max(y, box.top), box.bottom);
  return Math.hypot(x - nearestX, y - nearestY) < 7;
}

function candidates(px: number, py: number): Candidate[] {
  const spots: Candidate[] = [];
  for (const lift of [12, 22, 32]) {
    spots.push({ x: px, y: py - lift, anchor: "middle" });
    spots.push({ x: px, y: py + lift + 8, anchor: "middle" });
    spots.push({ x: px + 9, y: py + 4, anchor: "start" });
    spots.push({ x: px - 9, y: py + 4, anchor: "end" });
    spots.push({ x: px + 9, y: py - lift + 2, anchor: "start" });
    spots.push({ x: px - 9, y: py - lift + 2, anchor: "end" });
    spots.push({ x: px + 9, y: py + lift + 6, anchor: "start" });
    spots.push({ x: px - 9, y: py + lift + 6, anchor: "end" });
  }
  return spots;
}

function overlapArea(a: MapLabelBox, b: MapLabelBox): number {
  const width = Math.min(a.right, b.right) - Math.max(a.left, b.left);
  const height = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
  return width > 0 && height > 0 ? width * height : 0;
}

export function placeMapLabels(
  places: MapLabelInput[],
  width = MAP_VIEW_WIDTH,
  height = MAP_VIEW_HEIGHT,
): PlacedMapLabel[] {
  const points = places.map((place) => ({
    ...place,
    px: (place.x / 100) * width,
    py: (place.y / 100) * height,
    lines: mapLabelLines(place.label),
  }));
  const order = [...points].sort((a, b) => a.py - b.py || a.px - b.px || a.id.localeCompare(b.id));
  const placed: PlacedMapLabel[] = [];

  for (const place of order) {
    let best: PlacedMapLabel | null = null;
    let bestScore = Number.POSITIVE_INFINITY;
    for (const candidate of candidates(place.px, place.py)) {
      const box = boxFor(candidate, place.lines);
      const label: PlacedMapLabel = {
        id: place.id,
        lines: place.lines,
        x: candidate.x,
        y: candidate.y,
        anchor: candidate.anchor,
        box,
      };
      let score = 0;
      if (!inside(box, width, height)) score += 1000;
      for (const other of placed) score += overlapArea(box, other.box) * 4;
      for (const other of points) {
        if (coversDot(box, other.px, other.py)) score += other.id === place.id ? 8 : 40;
      }
      if (score === 0) {
        best = label;
        break;
      }
      if (score < bestScore) {
        best = label;
        bestScore = score;
      }
    }
    if (best) placed.push(best);
  }

  const byId = new Map(placed.map((label) => [label.id, label]));
  return places.map((place) => byId.get(place.id)).filter((label): label is PlacedMapLabel => Boolean(label));
}

export function mapLabelsOverlap(labels: PlacedMapLabel[]): boolean {
  for (let i = 0; i < labels.length; i += 1) {
    for (let j = i + 1; j < labels.length; j += 1) {
      if (overlaps(labels[i].box, labels[j].box)) return true;
    }
  }
  return false;
}
