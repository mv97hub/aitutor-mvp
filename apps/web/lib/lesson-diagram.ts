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

export type LessonDiagram = BoxesDiagram | CompareDiagram;

const MAX_LABEL = 32;
const MARKUP = /[<>&]|:\/\/|www\.|javascript:/i;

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

export function readLessonDiagram(value: unknown): LessonDiagram | null {
  if (!value || typeof value !== "object" || Array.isArray(value)) return null;
  const diagram = value as Record<string, unknown>;
  if (diagram.kind === "boxes") return boxes(diagram);
  if (diagram.kind === "compare") return compare(diagram);
  return null;
}

export function lessonDiagramCaption(diagram: LessonDiagram): string {
  if (diagram.kind === "boxes") {
    const path = diagram.labels.join(diagram.layout === "cycle" ? ", then back to " : ", then ");
    if (diagram.layout === "cycle") {
      return `Cycle: ${diagram.labels.join(", ")}, then back to ${diagram.labels[0]}.`;
    }
    return `Steps: ${path}.`;
  }
  const rows = diagram.rows.map((row) => `${row.left} and ${row.right}`).join("; ");
  return `${diagram.left_title} compared with ${diagram.right_title}: ${rows}.`;
}
