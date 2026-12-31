/** Work panel, phone pane, and lesson order for the three-column studio. */

export type WorkPanel = "settings" | "maps" | "import" | "history" | "lesson";
export type StudioPane = "courses" | "outline" | "work" | "ai";

const PANES = new Set<StudioPane>(["courses", "outline", "work", "ai"]);

export function workPanelOf(query: { kc?: string | null; panel?: string | null }): WorkPanel {
  if (query.kc) return "lesson";
  if (query.panel === "maps" || query.panel === "import" || query.panel === "history") return query.panel;
  return "settings";
}

export function studioPaneOf(value: string | null | undefined, fallback: StudioPane): StudioPane {
  return value && PANES.has(value as StudioPane) ? (value as StudioPane) : fallback;
}

export function pipelineUnfinished(
  pipeline: { pushed?: boolean } | null | undefined,
  componentCount = 0,
): boolean {
  if (componentCount > 0) return false;
  return !pipeline?.pushed;
}

export function defaultAiOpen(input: {
  kc?: string | null;
  mode?: string | null;
  unfinished: boolean;
}): boolean {
  if (input.mode === "chat") return true;
  if (input.kc) return false;
  return input.unfinished;
}

export function defaultStudioPane(input: { courseId?: string | null; kc?: string | null }): StudioPane {
  if (!input.courseId) return "courses";
  return "work";
}

export function lessonOrder(
  structure: { groups: { components: { id: string }[] }[] } | null | undefined,
  patchIds: readonly string[] = [],
): string[] {
  const ids = (structure?.groups ?? []).flatMap((group) => group.components.map((row) => row.id));
  for (const id of patchIds) {
    if (!ids.includes(id)) ids.push(id);
  }
  return ids;
}

export function lessonNeighbors(
  ids: readonly string[],
  current: string | null | undefined,
): { previous: string | null; next: string | null } {
  if (!current || ids.length < 2) return { previous: null, next: null };
  const index = ids.indexOf(current);
  if (index < 0) return { previous: null, next: null };
  return {
    previous: ids[(index - 1 + ids.length) % ids.length],
    next: ids[(index + 1) % ids.length],
  };
}

export function filterCoursesByTitle<T extends { title: string }>(courses: readonly T[], query: string): T[] {
  const needle = query.trim().toLowerCase();
  if (!needle) return [...courses];
  return courses.filter((course) => course.title.toLowerCase().includes(needle));
}
