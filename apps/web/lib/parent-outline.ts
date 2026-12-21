import type { KcBlueprint, KcBlueprintComponent, KcBlueprintUnit, KcPipeline } from "./kc.ts";

/** The outline counter. It counts lessons already planned and never moves backwards. */

export function outlineLessonCount(previous: number, next: number): number {
  const seen = Number.isFinite(previous) ? previous : 0;
  const incoming = Number.isFinite(next) ? next : 0;
  return Math.max(0, seen, incoming);
}

export function outlineProgressLabel(count: number): string {
  if (count <= 0) return "Planning the lessons…";
  if (count === 1) return "1 lesson planned so far";
  return `${count} lessons planned so far`;
}

/** Shown for the whole wait, including a retry after the first outline check fails. */
export function outlineWaitNote(): string {
  return "This can take a minute. The lessons will appear here when they are ready.";
}

export function outlineRetryNote(kind: string): string {
  if (kind === "busy") return "The model is busy. Waiting, then trying again.";
  return "The first outline did not pass the check. Trying again.";
}

/** A new lesson needs its own name. The second one is "New lesson 2". */
export function nextLessonTitle(titles: string[]): string {
  const taken = new Set(titles.map((title) => title.trim().toLowerCase()));
  if (!taken.has("new lesson")) return "New lesson";
  let number = 2;
  while (taken.has(`new lesson ${number}`)) number += 1;
  return `New lesson ${number}`;
}

/** The blueprint checker speaks to a model. The parent sees lessons. */
export function parentOutlineProblem(message: string): string {
  const text = message.replace(/\s+/g, " ").trim();
  if (/at least two components/i.test(text)) return "A course keeps at least two lessons.";
  if (/titles are distinct/i.test(text)) return "Two lessons have the same name. Give each lesson its own name.";
  if (/at most \d+ components/i.test(text)) return "That is too many lessons for one course.";
  const swapped = text.replace(/\bcomponents\b/gi, "lessons").replace(/\bcomponent\b/gi, "lesson");
  if (!swapped || swapped.length > 180 || /\.env|api_key/i.test(swapped)) return "The outline could not be saved.";
  return swapped.endsWith(".") ? swapped : `${swapped}.`;
}

function asText(value: unknown): string {
  return typeof value === "string" ? value : value == null ? "" : String(value);
}

/** Goals courses store an empty course-outcome list. Missing or object rows must not crash the editor. */
export function outlineOutcomeLines(value: unknown): string[] {
  if (!Array.isArray(value)) return [];
  return value
    .map((item) => {
      if (typeof item === "string") return item.trim();
      if (item && typeof item === "object" && "text" in item) return asText((item as { text?: unknown }).text).trim();
      return asText(item).trim();
    })
    .filter(Boolean);
}

function outlineComponent(raw: unknown): KcBlueprintComponent | null {
  if (!raw || typeof raw !== "object") return null;
  const item = raw as Record<string, unknown>;
  return {
    code: asText(item.code),
    title: asText(item.title),
    summary: asText(item.summary),
    prerequisites: Array.isArray(item.prerequisites) ? item.prerequisites.map(asText).filter(Boolean) : [],
    standards: Array.isArray(item.standards) ? item.standards.map(asText).filter(Boolean) : [],
    mastery_spec: item.mastery_spec as KcBlueprintComponent["mastery_spec"],
    extension: Boolean(item.extension),
  };
}

/** Read a stored blueprint even when a goals course left course outcomes empty or absent. */
export function normalizeOutlineBlueprint(raw: unknown): KcBlueprint | null {
  if (!raw || typeof raw !== "object") return null;
  const body = raw as { outcomes?: unknown; units?: unknown };
  const units: KcBlueprintUnit[] = [];
  for (const unit of Array.isArray(body.units) ? body.units : []) {
    if (!unit || typeof unit !== "object") continue;
    const row = unit as { title?: unknown; summary?: unknown; components?: unknown };
    const components = (Array.isArray(row.components) ? row.components : [])
      .map(outlineComponent)
      .filter((item): item is KcBlueprintComponent => item != null);
    units.push({
      title: asText(row.title),
      summary: asText(row.summary),
      components,
    });
  }
  if (units.length === 0) return null;
  return { outcomes: outlineOutcomeLines(body.outcomes), units };
}

export function pipelineWithOutline(pipeline: KcPipeline): KcPipeline {
  return { ...pipeline, blueprint: normalizeOutlineBlueprint(pipeline.blueprint) };
}
