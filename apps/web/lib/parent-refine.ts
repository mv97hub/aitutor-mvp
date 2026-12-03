/** The refine box. A proposal is only a preview until the parent applies it. */

export const REFINE_SHORTCUTS = [
  {
    id: "quiz",
    label: "Add a quiz at the end",
    text: "Add three multiple choice questions after the last activity.",
  },
  {
    id: "shorter",
    label: "Make it shorter",
    text: "Use fewer activities. Each thing this lesson teaches keeps at least one activity that teaches it and one that checks it.",
  },
  {
    id: "easier",
    label: "Make it easier",
    text: "Keep the same activities with simpler words, smaller steps, and one more worked step.",
  },
] as const;

export type RefineScope = "lesson" | "course";

export function tickedLessons<T extends { id: string }>(lessons: T[], ticks: Record<string, boolean>): T[] {
  return lessons.filter((lesson) => ticks[lesson.id] !== false);
}
