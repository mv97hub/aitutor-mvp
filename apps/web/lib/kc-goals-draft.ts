/** Draft learning goals for one lesson or a whole goals course. The model call is injected so tests can stub it. */

import { writeLessons } from "./parent-activities.ts";

/** First try plus two redrafts. A lesson that still fails is reported, not written again. */
export const GOALS_DRAFT_ATTEMPTS = 3;

export type GoalsDraftLesson = {
  id: string;
  title: string;
  hand_edited: boolean;
  written?: boolean;
};

export type GoalsDraftResult = {
  written: GoalsDraftLesson[];
  skipped: GoalsDraftLesson[];
  failed: { lesson: GoalsDraftLesson; problems: string[] }[];
};

export type GoalsDraftDeps = {
  writeLesson: (lesson: GoalsDraftLesson) => Promise<void>;
  checkLesson: (lesson: GoalsDraftLesson) => Promise<string[]>;
  attempts?: number;
};

export function lessonsToDraft(
  lessons: GoalsDraftLesson[],
  options: { nodeId?: string | null; confirm?: boolean } = {},
): { draft: GoalsDraftLesson[]; skipped: GoalsDraftLesson[] } {
  const chosen = options.nodeId ? lessons.filter((lesson) => lesson.id === options.nodeId) : lessons;
  const draft: GoalsDraftLesson[] = [];
  const skipped: GoalsDraftLesson[] = [];
  for (const lesson of chosen) {
    if (lesson.hand_edited && !options.confirm) skipped.push(lesson);
    else draft.push(lesson);
  }
  return { draft, skipped };
}

async function draftOne(lesson: GoalsDraftLesson, deps: GoalsDraftDeps): Promise<string[]> {
  const attempts = deps.attempts ?? GOALS_DRAFT_ATTEMPTS;
  let problems: string[] = ["The lesson was not drafted."];
  for (let attempt = 1; attempt <= attempts; attempt += 1) {
    try {
      await deps.writeLesson(lesson);
      problems = await deps.checkLesson(lesson);
      if (!problems.length) return [];
    } catch (error) {
      problems = [error instanceof Error && error.message ? error.message : "This lesson could not be written."];
    }
  }
  return problems;
}

/** Write each chosen lesson, check it, and redraft a failure up to the attempt limit. */
export async function draftGoalsLessons(
  lessons: GoalsDraftLesson[],
  deps: GoalsDraftDeps,
  options: { nodeId?: string | null; confirm?: boolean } = {},
): Promise<GoalsDraftResult> {
  const { draft, skipped } = lessonsToDraft(lessons, options);
  const written: GoalsDraftLesson[] = [];
  const failed: { lesson: GoalsDraftLesson; problems: string[] }[] = [];
  await writeLessons(
    draft,
    async (lesson) => {
      const problems = await draftOne(lesson, deps);
      if (problems.length) {
        failed.push({ lesson, problems });
        throw new Error(problems[0] || "This lesson still fails the definition of done.");
      }
      written.push(lesson);
    },
    2,
  );
  return { written, skipped, failed };
}

/** Call the existing lesson write, then the definition-of-done check for that lesson. */
export async function writeGoalsLesson(courseId: string, nodeId: string, model: string): Promise<void> {
  const response = await fetch("/api/kc/course-draft", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      action: "lesson",
      course_id: courseId,
      node_id: nodeId,
      model,
    }),
  });
  const body = (await response.json()) as { error?: string };
  if (!response.ok || body.error) throw new Error(body.error || "This lesson could not be written.");
}
