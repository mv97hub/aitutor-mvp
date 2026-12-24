import { studioHref, type CreatorSurface } from "./kc-creator-surface.ts";

/** Group Mark ready problems by lesson so the course page can link each editor. */

export type ReadyLesson = { id: string; title: string };

export type ReadyGroup = {
  id: string;
  title: string;
  href: string;
  problems: string[];
};

export type GroupedReadyProblems = {
  lessons: ReadyGroup[];
  course: string[];
};

export function lessonEditorHref(courseId: string, lessonId: string, surface: CreatorSurface = "desktop"): string {
  return studioHref(surface, { course: courseId, kc: lessonId });
}

export function groupReadyProblems(
  courseId: string,
  problems: string[],
  lessons: ReadyLesson[],
  surface: CreatorSurface = "desktop",
): GroupedReadyProblems {
  const byTitle = new Map<string, ReadyLesson[]>();
  for (const lesson of lessons) {
    const list = byTitle.get(lesson.title) ?? [];
    list.push(lesson);
    byTitle.set(lesson.title, list);
  }
  const grouped = new Map<string, ReadyGroup>();
  const course: string[] = [];
  for (const line of problems) {
    const split = line.indexOf(": ");
    const title = split > 0 ? line.slice(0, split) : "";
    const matches = title ? byTitle.get(title) : undefined;
    if (!matches?.length) {
      course.push(line);
      continue;
    }
    const lesson = matches[0];
    const current = grouped.get(lesson.id) ?? {
      id: lesson.id,
      title: lesson.title,
      href: lessonEditorHref(courseId, lesson.id, surface),
      problems: [],
    };
    current.problems.push(line.slice(split + 2));
    grouped.set(lesson.id, current);
  }
  return {
    lessons: lessons.map((lesson) => grouped.get(lesson.id)).filter((item): item is ReadyGroup => Boolean(item)),
    course,
  };
}

export function groupsFromReadiness(
  courseId: string,
  readiness: {
    lessons?: { id?: string; title?: string; problems?: string[] }[];
    course?: string[];
  },
  surface: CreatorSurface = "desktop",
): GroupedReadyProblems {
  const lessons: ReadyGroup[] = [];
  for (const lesson of readiness.lessons ?? []) {
    const problems = (lesson.problems ?? []).filter(Boolean);
    if (!problems.length || !lesson.id) continue;
    lessons.push({
      id: lesson.id,
      title: String(lesson.title || "Lesson"),
      href: lessonEditorHref(courseId, lesson.id, surface),
      problems,
    });
  }
  return { lessons, course: (readiness.course ?? []).filter(Boolean) };
}
