/** Counts the mobile course creator already tracks: written lessons, pipeline units, or finished components. */

export type MobileProgressNoun = "lesson" | "unit" | "component";

export type MobileCreatorProgress = {
  completed: number;
  pending: number;
  total: number;
  noun: MobileProgressNoun;
};

export type GoalsDraftCount = {
  written?: boolean;
};

export function goalsLessonProgress(lessons: GoalsDraftCount[]): MobileCreatorProgress {
  const completed = lessons.filter((lesson) => lesson.written).length;
  return counts(completed, lessons.length, "lesson");
}

export function unitProgress(pipeline: { units_done: number; units_total: number } | null): MobileCreatorProgress | null {
  if (!pipeline || pipeline.units_total <= 0) return null;
  const completed = Math.min(Math.max(0, pipeline.units_done), pipeline.units_total);
  return counts(completed, pipeline.units_total, "unit");
}

export function componentProgress(components: { marked_complete: boolean }[]): MobileCreatorProgress {
  const completed = components.filter((item) => item.marked_complete).length;
  return counts(completed, components.length, "component");
}

/** Goals courses count written lessons. Otherwise the wizard's unit counts, then finished components. */
export function studioMobileProgress(input: {
  lessonFormat?: "blocks" | "items";
  goalsLessons?: GoalsDraftCount[] | null;
  pipeline?: { units_done: number; units_total: number } | null;
  components?: { marked_complete: boolean }[];
}): MobileCreatorProgress {
  if (input.lessonFormat === "items" && input.goalsLessons && input.goalsLessons.length > 0) {
    return goalsLessonProgress(input.goalsLessons);
  }
  const units = unitProgress(input.pipeline ?? null);
  if (units) return units;
  if (input.components && input.components.length > 0) return componentProgress(input.components);
  return counts(0, 0, input.lessonFormat === "items" ? "lesson" : "unit");
}

export function progressLabel(progress: MobileCreatorProgress): string {
  return `${progress.completed} completed · ${progress.pending} pending`;
}

export function progressPercent(progress: MobileCreatorProgress): number {
  if (progress.total <= 0) return 0;
  return Math.round((progress.completed / progress.total) * 100);
}

function counts(completed: number, total: number, noun: MobileProgressNoun): MobileCreatorProgress {
  const safeTotal = Math.max(0, total);
  const safeCompleted = Math.min(Math.max(0, completed), safeTotal);
  return {
    completed: safeCompleted,
    pending: safeTotal - safeCompleted,
    total: safeTotal,
    noun,
  };
}
