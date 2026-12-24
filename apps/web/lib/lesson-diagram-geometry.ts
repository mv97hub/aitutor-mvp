/** Shared layout for checked lesson graphs. The renderer and the tests use the same points. */

import type { AdasDiagram, MarketDiagram, PpcDiagram } from "./lesson-diagram.ts";

export type Point = { x: number; y: number };
export type Segment = { x1: number; y1: number; x2: number; y2: number };

export const GRAPH_ORIGIN = { x: 36, y: 168 };
export const MARKET_SHIFT = 24;
export const ADAS_SHIFT = 22;
export const ADAS_MEET = { x: 136, y: 98 };

const MARKET_SUPPLY: Segment = { x1: 56, y1: 148, x2: 214, y2: 48 };
const MARKET_DEMAND: Segment = { x1: 56, y1: 48, x2: 214, y2: 148 };
const ADAS_AD: Segment = { x1: 56, y1: 48, x2: 216, y2: 148 };
const ADAS_SRAS: Segment = { x1: 56, y1: 148, x2: 216, y2: 48 };

export function shiftSegment(line: Segment, dx: number): Segment {
  return { x1: line.x1 + dx, y1: line.y1, x2: line.x2 + dx, y2: line.y2 };
}

export function xOnSegment(line: Segment, y: number): number {
  const span = line.y2 - line.y1;
  if (span === 0) return line.x1;
  const t = (y - line.y1) / span;
  return line.x1 + (line.x2 - line.x1) * t;
}

export function lineIntersection(a: Segment, b: Segment): Point {
  const d = (a.x1 - a.x2) * (b.y1 - b.y2) - (a.y1 - a.y2) * (b.x1 - b.x2);
  if (Math.abs(d) < 1e-9) return { x: (a.x1 + a.x2) / 2, y: (a.y1 + a.y2) / 2 };
  const t = ((a.x1 - b.x1) * (b.y1 - b.y2) - (a.y1 - b.y1) * (b.x1 - b.x2)) / d;
  return { x: a.x1 + t * (a.x2 - a.x1), y: a.y1 + t * (a.y2 - a.y1) };
}

export function pointOnSegment(point: Point, line: Segment, tolerance = 0.8): boolean {
  const dx = line.x2 - line.x1;
  const dy = line.y2 - line.y1;
  const length = Math.hypot(dx, dy) || 1;
  const distance = Math.abs((point.x - line.x1) * dy - (point.y - line.y1) * dx) / length;
  if (distance > tolerance) return false;
  const dot = (point.x - line.x1) * dx + (point.y - line.y1) * dy;
  return dot >= -tolerance && dot <= length * length + tolerance;
}

function marketDelta(shift: MarketDiagram["shift"]): number {
  if (shift.endsWith("_right")) return MARKET_SHIFT;
  if (shift.endsWith("_left")) return -MARKET_SHIFT;
  return 0;
}

export function marketLayout(shift: MarketDiagram["shift"]) {
  const dx = marketDelta(shift);
  const supply = shift.startsWith("supply") ? shiftSegment(MARKET_SUPPLY, dx) : MARKET_SUPPLY;
  const demand = shift.startsWith("demand") ? shiftSegment(MARKET_DEMAND, dx) : MARKET_DEMAND;
  return {
    supplyBase: MARKET_SUPPLY,
    demandBase: MARKET_DEMAND,
    supply,
    demand,
    shifted: shift === "none" ? null : shift.startsWith("supply") ? supply : demand,
    equilibrium: lineIntersection(supply, demand),
  };
}

function adasDelta(shift: AdasDiagram["shift"]): number {
  if (shift.endsWith("_right")) return ADAS_SHIFT;
  if (shift.endsWith("_left")) return -ADAS_SHIFT;
  return 0;
}

export function adasLayout(shift: AdasDiagram["shift"]) {
  const dx = adasDelta(shift);
  const ad = shift.startsWith("ad") ? shiftSegment(ADAS_AD, dx) : ADAS_AD;
  const sras = shift.startsWith("sras") ? shiftSegment(ADAS_SRAS, dx) : ADAS_SRAS;
  const lrasX = shift.startsWith("lras") ? ADAS_MEET.x + dx : ADAS_MEET.x;
  return {
    adBase: ADAS_AD,
    srasBase: ADAS_SRAS,
    lrasBaseX: ADAS_MEET.x,
    ad,
    sras,
    lrasX,
    meet: ADAS_MEET,
    shortRun: lineIntersection(ad, sras),
  };
}

export type PpcEnds = { top: number; right: number };

export function ppcEnds(shift: PpcDiagram["shift"]): PpcEnds {
  if (shift === "out") return { top: 28, right: 244 };
  if (shift === "in") return { top: 56, right: 204 };
  return { top: 40, right: 228 };
}

export function ppcCurvePath(shape: PpcDiagram["shape"], ends: PpcEnds): string {
  if (shape === "straight") return `M 36 ${ends.top} L ${ends.right} 168`;
  return `M 36 ${ends.top} Q ${ends.right - 8} ${ends.top + 8} ${ends.right} 168`;
}

function quadPoint(t: number, p0: Point, p1: Point, p2: Point): Point {
  const u = 1 - t;
  return {
    x: u * u * p0.x + 2 * u * t * p1.x + t * t * p2.x,
    y: u * u * p0.y + 2 * u * t * p1.y + t * t * p2.y,
  };
}

export function ppcOnCurve(shape: PpcDiagram["shape"], ends: PpcEnds, t: number): Point {
  if (shape === "straight") {
    return { x: 36 + (ends.right - 36) * t, y: ends.top + (168 - ends.top) * t };
  }
  return quadPoint(t, { x: 36, y: ends.top }, { x: ends.right - 8, y: ends.top + 8 }, { x: ends.right, y: 168 });
}

export function ppcPoint(role: PpcDiagram["points"][number]["role"], shape: PpcDiagram["shape"], index: number): Point {
  const t = 0.42 + index * 0.12;
  const on = ppcOnCurve(shape, ppcEnds("none"), Math.min(t, 0.72));
  if (role === "on") return on;
  if (role === "inside") return { x: on.x - 38 - index * 8, y: on.y + 28 + index * 6 };
  return { x: on.x + 28 + index * 8, y: on.y - 26 - index * 4 };
}

export function distanceToPpc(point: Point, shape: PpcDiagram["shape"], ends: PpcEnds): number {
  let best = Number.POSITIVE_INFINITY;
  for (let i = 0; i <= 400; i += 1) {
    const sample = ppcOnCurve(shape, ends, i / 400);
    best = Math.min(best, Math.hypot(point.x - sample.x, point.y - sample.y));
  }
  return best;
}

export function ppcRadius(point: Point): number {
  return Math.hypot(point.x - GRAPH_ORIGIN.x, GRAPH_ORIGIN.y - point.y);
}
