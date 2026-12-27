/** Checked goals-lesson figures. The model describes; this module only accepts a clean spec. */

export type BoxesDiagram = {
  kind: "boxes";
  layout: "row" | "cycle";
  labels: string[];
};

export type CompareDiagram = {
  kind: "compare";
  left_title: string;
  right_title: string;
  rows: { left: string; right: string }[];
};

export type TimelineDiagram = {
  kind: "timeline";
  events: { when: string; label: string }[];
};

export type BarsDiagram = {
  kind: "bars";
  bars: { label: string; value: number }[];
};

export type PpcDiagram = {
  kind: "ppc";
  x_label: string;
  y_label: string;
  shape: "bowed" | "straight";
  points: { label: string; role: "on" | "inside" | "outside" }[];
  shift: "out" | "in" | "none";
};

export type MarketDiagram = {
  kind: "market";
  x_label: string;
  y_label: string;
  supply: "up";
  demand: "down";
  shift: "none" | "supply_left" | "supply_right" | "demand_left" | "demand_right";
};

export type AdasDiagram = {
  kind: "adas";
  x_label: string;
  y_label: string;
  shift: "none" | "ad_left" | "ad_right" | "sras_left" | "sras_right" | "lras_left" | "lras_right";
};

export type MapDiagram = {
  kind: "map";
  map_id: string;
  title: string;
  outline: string;
  places: { id: string; label: string; x: number; y: number }[];
  routes: { id: string; label: string; place_ids: string[] }[];
  highlight_places: string[];
  highlight_routes: string[];
  caption: string;
};

export type LessonDiagram =
  | BoxesDiagram
  | CompareDiagram
  | TimelineDiagram
  | BarsDiagram
  | PpcDiagram
  | MarketDiagram
  | AdasDiagram
  | MapDiagram;

const MAX_LABEL = 32;
const MAX_BAR = 100;
const MAX_BAR_RATIO = 20;
const MARKUP = /[<>&]|:\/\/|www\.|javascript:/i;
const PPC_SHIFTS = new Set(["out", "in", "none"]);
const MARKET_SHIFTS = new Set(["none", "supply_left", "supply_right", "demand_left", "demand_right"]);
const ADAS_SHIFTS = new Set(["none", "ad_left", "ad_right", "sras_left", "sras_right", "lras_left", "lras_right"]);
const PPC_ROLES = new Set(["on", "inside", "outside"]);

function label(value: unknown): string | null {
  if (typeof value !== "string") return null;
  const text = value.split(/\s+/).filter(Boolean).join(" ");
  if (!text || text.length > MAX_LABEL) return null;
  for (const char of text) {
    if (char.charCodeAt(0) < 32) return null;
  }
  if (MARKUP.test(text)) return null;
  return text;
}

function keysAre(value: Record<string, unknown>, required: string[], optional: string[] = []): boolean {
  const keys = Object.keys(value);
  if (required.some((key) => !keys.includes(key))) return false;
  return keys.every((key) => required.includes(key) || optional.includes(key));
}

function shiftOf(value: unknown, allowed: Set<string>): string | null {
  if (value === undefined) return "none";
  if (typeof value !== "string" || !allowed.has(value)) return null;
  return value;
}

function barValue(value: unknown): number | null {
  if (typeof value !== "number" || !Number.isFinite(value) || value < 0 || value > MAX_BAR) return null;
  return value;
}

function boxes(value: Record<string, unknown>): BoxesDiagram | null {
  const keys = Object.keys(value).sort().join(",");
  if (keys !== "kind,labels,layout") return null;
  if (value.layout !== "row" && value.layout !== "cycle") return null;
  if (!Array.isArray(value.labels) || value.labels.length < 2 || value.labels.length > 5) return null;
  const labels: string[] = [];
  for (const item of value.labels) {
    const text = label(item);
    if (!text) return null;
    labels.push(text);
  }
  return { kind: "boxes", layout: value.layout, labels };
}

function compare(value: Record<string, unknown>): CompareDiagram | null {
  const keys = Object.keys(value).sort().join(",");
  if (keys !== "kind,left_title,right_title,rows") return null;
  const leftTitle = label(value.left_title);
  const rightTitle = label(value.right_title);
  if (!leftTitle || !rightTitle) return null;
  if (!Array.isArray(value.rows) || value.rows.length < 2 || value.rows.length > 3) return null;
  const rows: { left: string; right: string }[] = [];
  for (const item of value.rows) {
    if (!item || typeof item !== "object" || Array.isArray(item)) return null;
    const row = item as Record<string, unknown>;
    if (Object.keys(row).sort().join(",") !== "left,right") return null;
    const left = label(row.left);
    const right = label(row.right);
    if (!left || !right) return null;
    rows.push({ left, right });
  }
  return { kind: "compare", left_title: leftTitle, right_title: rightTitle, rows };
}

function timeline(value: Record<string, unknown>): TimelineDiagram | null {
  if (Object.keys(value).sort().join(",") !== "events,kind") return null;
  if (!Array.isArray(value.events) || value.events.length < 3 || value.events.length > 6) return null;
  const events: { when: string; label: string }[] = [];
  for (const item of value.events) {
    if (!item || typeof item !== "object" || Array.isArray(item)) return null;
    const event = item as Record<string, unknown>;
    if (Object.keys(event).sort().join(",") !== "label,when") return null;
    const when = label(event.when);
    const text = label(event.label);
    if (!when || !text) return null;
    events.push({ when, label: text });
  }
  return { kind: "timeline", events };
}

function bars(value: Record<string, unknown>): BarsDiagram | null {
  if (Object.keys(value).sort().join(",") !== "bars,kind") return null;
  if (!Array.isArray(value.bars) || value.bars.length < 2 || value.bars.length > 5) return null;
  const rows: { label: string; value: number }[] = [];
  const positives: number[] = [];
  for (const item of value.bars) {
    if (!item || typeof item !== "object" || Array.isArray(item)) return null;
    const bar = item as Record<string, unknown>;
    if (Object.keys(bar).sort().join(",") !== "label,value") return null;
    const text = label(bar.label);
    const amount = barValue(bar.value);
    if (!text || amount === null) return null;
    rows.push({ label: text, value: amount });
    if (amount > 0) positives.push(amount);
  }
  if (positives.length && Math.max(...positives) / Math.min(...positives) > MAX_BAR_RATIO) return null;
  return { kind: "bars", bars: rows };
}

function ppc(value: Record<string, unknown>): PpcDiagram | null {
  if (!keysAre(value, ["kind", "x_label", "y_label", "shape", "points"], ["shift"])) return null;
  const xLabel = label(value.x_label);
  const yLabel = label(value.y_label);
  const shift = shiftOf(value.shift, PPC_SHIFTS);
  if (!xLabel || !yLabel || (value.shape !== "bowed" && value.shape !== "straight") || !shift) return null;
  if (!Array.isArray(value.points) || value.points.length < 2 || value.points.length > 4) return null;
  const points: { label: string; role: "on" | "inside" | "outside" }[] = [];
  for (const item of value.points) {
    if (!item || typeof item !== "object" || Array.isArray(item)) return null;
    const point = item as Record<string, unknown>;
    if (Object.keys(point).sort().join(",") !== "label,role") return null;
    const text = label(point.label);
    if (!text || typeof point.role !== "string" || !PPC_ROLES.has(point.role)) return null;
    points.push({ label: text, role: point.role as "on" | "inside" | "outside" });
  }
  return {
    kind: "ppc",
    x_label: xLabel,
    y_label: yLabel,
    shape: value.shape,
    points,
    shift: shift as PpcDiagram["shift"],
  };
}

function market(value: Record<string, unknown>): MarketDiagram | null {
  if (!keysAre(value, ["kind", "x_label", "y_label", "supply", "demand"], ["shift"])) return null;
  const xLabel = label(value.x_label);
  const yLabel = label(value.y_label);
  const shift = shiftOf(value.shift, MARKET_SHIFTS);
  if (!xLabel || !yLabel || !shift) return null;
  if (value.supply !== "up" || value.demand !== "down") return null;
  return {
    kind: "market",
    x_label: xLabel,
    y_label: yLabel,
    supply: "up",
    demand: "down",
    shift: shift as MarketDiagram["shift"],
  };
}

function adas(value: Record<string, unknown>): AdasDiagram | null {
  if (!keysAre(value, ["kind", "x_label", "y_label"], ["shift"])) return null;
  const xLabel = label(value.x_label);
  const yLabel = label(value.y_label);
  const shift = shiftOf(value.shift, ADAS_SHIFTS);
  if (!xLabel || !yLabel || !shift) return null;
  return { kind: "adas", x_label: xLabel, y_label: yLabel, shift: shift as AdasDiagram["shift"] };
}

const MAP_OUTLINES = new Set([
  "aegean",
  "europe-1914",
  "britain-india",
  "ww2-theaters",
  "pacific",
  "mediterranean",
  "western-europe",
]);
const MAP_ID = /^[a-z][a-z0-9-]{0,31}$/;

function mapId(value: unknown): string | null {
  if (typeof value !== "string" || !MAP_ID.test(value)) return null;
  return value;
}

function mapCoord(value: unknown): number | null {
  if (typeof value !== "number" || !Number.isFinite(value) || value < 0 || value > 100) return null;
  return value;
}

function storedMap(value: Record<string, unknown>): MapDiagram | null {
  const required = [
    "kind",
    "map_id",
    "title",
    "outline",
    "places",
    "routes",
    "highlight_places",
    "highlight_routes",
    "caption",
  ];
  if (!keysAre(value, required)) return null;
  const map_id = mapId(value.map_id);
  const title = typeof value.title === "string" ? value.title.split(/\s+/).filter(Boolean).join(" ") : "";
  const caption = typeof value.caption === "string" ? value.caption.split(/\s+/).filter(Boolean).join(" ") : "";
  if (!map_id || !title || title.length > 48 || !caption || caption.length > 120) return null;
  if (MARKUP.test(title) || MARKUP.test(caption)) return null;
  if (typeof value.outline !== "string" || (!MAP_OUTLINES.has(value.outline) && !/^crop-[a-z0-9-]{1,26}$/.test(value.outline))) {
    return null;
  }
  if (!Array.isArray(value.places) || value.places.length < 2 || value.places.length > 8) return null;
  const places: MapDiagram["places"] = [];
  const placeIds = new Set<string>();
  for (const item of value.places) {
    if (!item || typeof item !== "object" || Array.isArray(item)) return null;
    const place = item as Record<string, unknown>;
    if (Object.keys(place).sort().join(",") !== "id,label,x,y") return null;
    const id = mapId(place.id);
    const text = label(place.label);
    const x = mapCoord(place.x);
    const y = mapCoord(place.y);
    if (!id || !text || x === null || y === null || placeIds.has(id)) return null;
    placeIds.add(id);
    places.push({ id, label: text, x, y });
  }
  if (!Array.isArray(value.routes) || value.routes.length > 4) return null;
  const routes: MapDiagram["routes"] = [];
  const routeIds = new Set<string>();
  for (const item of value.routes) {
    if (!item || typeof item !== "object" || Array.isArray(item)) return null;
    const route = item as Record<string, unknown>;
    if (Object.keys(route).sort().join(",") !== "id,label,place_ids") return null;
    const id = mapId(route.id);
    const text = label(route.label);
    if (!id || !text || routeIds.has(id) || placeIds.has(id) || !Array.isArray(route.place_ids)) return null;
    if (route.place_ids.length < 2 || route.place_ids.length > 8) return null;
    const hops: string[] = [];
    for (const hop of route.place_ids) {
      const hopId = mapId(hop);
      if (!hopId || !placeIds.has(hopId)) return null;
      hops.push(hopId);
    }
    routeIds.add(id);
    routes.push({ id, label: text, place_ids: hops });
  }
  if (!Array.isArray(value.highlight_places) || !Array.isArray(value.highlight_routes)) return null;
  const highlight_places: string[] = [];
  for (const item of value.highlight_places) {
    const id = mapId(item);
    if (!id || !placeIds.has(id) || highlight_places.includes(id)) return null;
    highlight_places.push(id);
  }
  const highlight_routes: string[] = [];
  for (const item of value.highlight_routes) {
    const id = mapId(item);
    if (!id || !routeIds.has(id) || highlight_routes.includes(id)) return null;
    highlight_routes.push(id);
  }
  return {
    kind: "map",
    map_id,
    title,
    outline: value.outline,
    places,
    routes,
    highlight_places,
    highlight_routes,
    caption,
  };
}

export function readLessonDiagram(value: unknown): LessonDiagram | null {
  if (!value || typeof value !== "object" || Array.isArray(value)) return null;
  const diagram = value as Record<string, unknown>;
  if (diagram.kind === "boxes") return boxes(diagram);
  if (diagram.kind === "compare") return compare(diagram);
  if (diagram.kind === "timeline") return timeline(diagram);
  if (diagram.kind === "bars") return bars(diagram);
  if (diagram.kind === "ppc") return ppc(diagram);
  if (diagram.kind === "market") return market(diagram);
  if (diagram.kind === "adas") return adas(diagram);
  if (diagram.kind === "map") return storedMap(diagram);
  return null;
}

function shiftWords(shift: string): string {
  if (shift === "none") return "";
  return ` Shift: ${shift.replaceAll("_", " ")}.`;
}

export function lessonDiagramCaption(diagram: LessonDiagram): string {
  if (diagram.kind === "boxes") {
    const path = diagram.labels.join(diagram.layout === "cycle" ? ", then back to " : ", then ");
    if (diagram.layout === "cycle") {
      return `Cycle: ${diagram.labels.join(", ")}, then back to ${diagram.labels[0]}.`;
    }
    return `Steps: ${path}.`;
  }
  if (diagram.kind === "compare") {
    const rows = diagram.rows.map((row) => `${row.left} and ${row.right}`).join("; ");
    return `${diagram.left_title} compared with ${diagram.right_title}: ${rows}.`;
  }
  if (diagram.kind === "timeline") {
    const events = diagram.events.map((event) => `${event.when}, ${event.label}`).join("; ");
    return `Timeline: ${events}.`;
  }
  if (diagram.kind === "bars") {
    const rows = diagram.bars.map((bar) => `${bar.label} ${bar.value}`).join(", ");
    return `Bars: ${rows}.`;
  }
  if (diagram.kind === "ppc") {
    const points = diagram.points.map((point) => `${point.label} ${point.role}`).join(", ");
    const shape = diagram.shape === "bowed" ? "bowed curve" : "straight line";
    return `PPC of ${diagram.y_label} and ${diagram.x_label}: ${shape}. ${points}.${shiftWords(diagram.shift)}`;
  }
  if (diagram.kind === "market") {
    return `Market of ${diagram.y_label} and ${diagram.x_label}. Supply slopes up, demand slopes down, equilibrium marked.${shiftWords(diagram.shift)}`;
  }
  if (diagram.kind === "map") {
    const places = diagram.highlight_places
      .map((id) => diagram.places.find((place) => place.id === id)?.label)
      .filter(Boolean);
    const routes = diagram.highlight_routes
      .map((id) => diagram.routes.find((route) => route.id === id)?.label)
      .filter(Boolean);
    const bits = [...places, ...routes];
    const highlighted = bits.length ? ` Highlighted: ${bits.join(", ")}.` : "";
    return `${diagram.title}. ${diagram.caption}${highlighted}`;
  }
  return `AD AS of ${diagram.y_label} and ${diagram.x_label}. AD, SRAS, and LRAS.${shiftWords(diagram.shift)}`;
}
