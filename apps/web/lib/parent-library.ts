import { activityName, lessonTypeName } from "./parent-review.ts";

/** Fifty rows is the catalog page. The pictures use a shorter page so the table fits. */
export const LIBRARY_PAGE_SIZE = 50;

export const LIBRARY_AGES = ["6-8", "9-11", "12-14", "15-17", "18+"] as const;

export const NO_STARTS = "No one has started this yet.";
export const NOT_YET_RATED = "Not yet rated";

export const START_NOTE =
  "A start is one time a child opened the course. Restarting counts as a new start. This is not a score, and it is not how far through the lessons one child got.";

export type LibrarySort = "title" | "newest" | "finished" | "rating";
export type LibraryMaker = "" | "parents" | "kinder";

export const RATE_AFTER_START = "You can rate this after one of your children starts it.";
export const COMMENT_LIMIT = 280;

export type LibraryQuery = {
  q: string;
  audiences: string[];
  maker: LibraryMaker;
  sort: LibrarySort;
  minRating: 0 | 4;
  page: number;
};

export type LibraryCourse = {
  id: string;
  title: string;
  audience: string;
  lesson_count: number;
  maker_name: string;
  yours: boolean;
  rating_average: number | null;
  rating_count: number | null;
  starts: number | null;
  finished: number | null;
};

export type LibraryPage = {
  total: number;
  page: number;
  page_size: number;
  courses: LibraryCourse[];
};

export type LibraryActivity = { id: string; type: string; title?: string };

export type LibraryLesson = {
  id: string;
  code: string;
  title: string;
  lesson_type: string;
  activities: LibraryActivity[];
};

export type LibraryUnit = { title: string; lessons: LibraryLesson[] };

export type LibraryDetail = {
  id: string;
  title: string;
  description: string;
  audience: string;
  lesson_count: number;
  published_at: string | null;
  maker_name: string;
  included: boolean;
  yours: boolean;
  units: LibraryUnit[];
  starts: number;
  finished: number | null;
  completion_sentence: string;
  rating_average: number | null;
  rating_count: number | null;
  can_rate: boolean;
  my_rating: { stars: number; comment: string } | null;
  comments: LibraryComment[];
};

export type LibraryComment = {
  parent_name: string;
  stars: number;
  comment: string;
  updated_at: string;
};

export const EMPTY_LIBRARY_QUERY: LibraryQuery = {
  q: "",
  audiences: [],
  maker: "",
  sort: "title",
  minRating: 0,
  page: 1,
};

export function libraryApiPath(parentId: string, query: LibraryQuery): string {
  const params = new URLSearchParams();
  const q = query.q.trim();
  if (q) params.set("q", q);
  for (const band of LIBRARY_AGES) {
    if (query.audiences.includes(band)) params.append("audience", band);
  }
  if (query.maker) params.set("maker", query.maker);
  if (query.sort === "newest" || query.sort === "finished" || query.sort === "rating") params.set("sort", query.sort);
  if (query.minRating === 4) params.set("min_rating", "4");
  if (query.page > 1) params.set("page", String(query.page));
  const text = params.toString();
  return `/parents/${parentId}/library${text ? `?${text}` : ""}`;
}

export function libraryFiltersOn(
  query: Pick<LibraryQuery, "q" | "audiences" | "maker" | "sort" | "minRating">,
): boolean {
  return Boolean(
    query.q.trim() ||
      query.audiences.length > 0 ||
      query.maker ||
      query.minRating === 4 ||
      query.sort === "newest" ||
      query.sort === "finished" ||
      query.sort === "rating",
  );
}

/** "Showing 1–50 of 186". An empty catalog is "Showing 0 of 0". */
export function libraryRange(page: number, pageSize: number, total: number): string {
  if (total <= 0 || pageSize <= 0) return "Showing 0 of 0";
  const start = (page - 1) * pageSize + 1;
  if (start > total) return `Showing 0 of ${total}`;
  const end = Math.min(page * pageSize, total);
  return `Showing ${start}–${end} of ${total}`;
}

export function ratingLabel(
  course: Pick<LibraryCourse, "rating_average" | "rating_count">,
): { kind: "dash" } | { kind: "score"; average: string; count: number } {
  if (course.rating_average == null || course.rating_count == null || course.rating_count <= 0) {
    return { kind: "dash" };
  }
  return { kind: "score", average: course.rating_average.toFixed(1), count: course.rating_count };
}

export function finishedLabel(
  course: Pick<LibraryCourse, "starts" | "finished">,
): { kind: "dash" } | { kind: "text"; text: string } {
  if (course.starts == null || course.finished == null || course.starts <= 0) return { kind: "dash" };
  if (course.starts < 10) return { kind: "text", text: `${course.finished} of ${course.starts}` };
  const percent = Math.round((course.finished / course.starts) * 100);
  return { kind: "text", text: `${percent}%` };
}

export function completionCopy(starts: number, finished: number | null, sentence: string): {
  headline: string;
  detail: string;
  note: string;
} {
  if (starts <= 0) return { headline: "", detail: sentence || NO_STARTS, note: "" };
  if (finished == null) return { headline: "—", detail: "", note: "" };
  const note = START_NOTE;
  if (starts < 10) {
    const noun = starts === 1 ? "start" : "starts";
    return { headline: "", detail: sentence || `${finished} of ${starts} ${noun} finished`, note };
  }
  const percent = Math.round((finished / starts) * 100);
  return {
    headline: `${percent}%`,
    detail: sentence || `${percent}% of starts finished`,
    note: `${finished} of ${starts}. ${note}`,
  };
}

export function ratingCopy(average: number | null, count: number | null): {
  headline: string;
  detail: string;
  empty: boolean;
} {
  if (average == null || count == null || count <= 0) {
    return { headline: "", detail: NOT_YET_RATED, empty: true };
  }
  const parents = count === 1 ? "parent" : "parents";
  return { headline: average.toFixed(1), detail: `from ${count} ${parents}`, empty: false };
}

/** "4 of 5" beside the stars. Nothing chosen yet asks for a choice. */
export function starWords(stars: number | null): string {
  if (stars == null || stars < 1 || stars > 5) return "Choose 1 to 5";
  return `${stars} of 5`;
}

export function lessonMeta(lessonType: string, activityCount: number): string {
  const type = lessonTypeName(lessonType);
  const activities =
    activityCount === 0 ? "No activities" : activityCount === 1 ? "1 activity" : `${activityCount} activities`;
  return type ? `${type} · ${activities}` : activities;
}

export function activityLabel(type: string, title = ""): string {
  const named = title.trim();
  return named || activityName(type);
}

/** Unit titles from the blueprint stay as written. A bare title gains "Unit 1 · ". */
export function unitHeading(index: number, title: string): string {
  const cleaned = title.trim();
  if (!cleaned) return "";
  if (/^unit\b/i.test(cleaned)) return cleaned;
  return `Unit ${index} · ${cleaned}`;
}

export function makerLine(course: Pick<LibraryDetail, "included" | "maker_name">): string {
  return course.included ? "Included with Kinder Computers" : `Made by ${course.maker_name}`;
}
