import { knownStudentId } from "./menu-pages.ts";

/** There is no login. A parent id in the URL is the only gate, like the kid pages. */
export type Parent = {
  id: string;
  name: string;
  created_at: string;
  child_count: number;
};

export type ParentChatSummary = {
  id: string;
  student_id: string;
  student_display_name: string;
  course_id: string;
  course_code: string;
  course_title: string;
  kc_id: string;
  kc_code: string;
  kc_title: string;
  step_label: string;
  status: string;
  score: number | null;
  created_at: string;
  updated_at: string;
  message_count: number;
};

/** The parent chat detail has no prompts key. The server never sends one. */
export type ParentChatDetail = {
  id: string;
  status: string;
  step_label: string;
  score: number | null;
  attempts: number;
  created_at: string;
  updated_at: string;
  student: { id: string; display_name: string };
  course: { id: string; code: string; title: string };
  component: { id: string; code: string; title: string };
  messages: { id: string; role: "user" | "assistant"; content: string; seq: number; created_at: string }[];
};

/** Ids are UUIDs. Anything else is not a parent, child, or chat. */
export function knownId(value: string | null | undefined): string | null {
  return knownStudentId(value);
}

export type ParentSection = "home" | "chats" | "progress" | "courses" | "library" | "settings";

export function parentHome(parentId: string): string {
  return `/parent/${parentId}`;
}

export function parentSettings(parentId: string): string {
  return `/parent/${parentId}/settings`;
}

export function parentChats(parentId: string, studentId: string): string {
  return `/parent/${parentId}/child/${studentId}/chats`;
}

export function parentProgress(parentId: string, studentId: string, courseId?: string): string {
  const base = `/parent/${parentId}/child/${studentId}/progress`;
  return courseId ? `${base}?course=${encodeURIComponent(courseId)}` : base;
}

export function parentCourses(parentId: string): string {
  return `/parent/${parentId}/courses`;
}

export function parentLibrary(parentId: string): string {
  return `/parent/${parentId}/library`;
}

export function parentLibraryCourse(parentId: string, courseId: string): string {
  return `/parent/${parentId}/library/${courseId}`;
}

export function parentBuilder(parentId: string, courseId: string): string {
  return `/parent/${parentId}/courses/${courseId}`;
}

/** Chats and Progress follow the child. Dashboard, Courses, Course Library, and Settings stay put. */
export function parentChildHref(section: ParentSection, parentId: string, studentId: string): string | null {
  if (section === "chats") return parentChats(parentId, studentId);
  if (section === "progress") return parentProgress(parentId, studentId);
  return null;
}

export type ParentTab = { id: ParentSection; href: string | null; label: string };

/** The parent bar, in order. Chats and Progress have no link until a child is chosen. */
export function parentTabs(parentId: string, studentId?: string | null): ParentTab[] {
  const childId = studentId?.trim() || "";
  return [
    { id: "home", href: parentHome(parentId), label: "Dashboard" },
    { id: "chats", href: childId ? parentChats(parentId, childId) : null, label: "Chats" },
    { id: "progress", href: childId ? parentProgress(parentId, childId) : null, label: "Progress" },
    { id: "courses", href: parentCourses(parentId), label: "Courses" },
    { id: "library", href: parentLibrary(parentId), label: "Course Library" },
    { id: "settings", href: parentSettings(parentId), label: "Settings" },
  ];
}

/** A course this parent started from the Courses tab. A draft is not on any child's list. */
export type ParentCourse = {
  id: string;
  title: string;
  description: string;
  audience: string;
  lesson_count: number;
  status: "draft" | "published";
  published_at: string | null;
  created_at: string;
  updated_at: string;
  can_delete: boolean;
  delete_blocked: string;
};

export const PARENT_COURSE_AGES = ["6-8", "9-11", "12-14", "15-17", "18+"] as const;
export const DEFAULT_PARENT_COURSE_AGES = "9-11";
export const PARENT_COURSE_TITLE_MAX = 240;

/** The age band for a new course: the child's own band when it is one the course creator accepts. */
export function parentCourseAges(ageBand: string | null | undefined): string {
  const cleaned = (ageBand ?? "").trim();
  return (PARENT_COURSE_AGES as readonly string[]).includes(cleaned) ? cleaned : DEFAULT_PARENT_COURSE_AGES;
}

export function splitParentCourses(courses: readonly ParentCourse[]): {
  drafts: ParentCourse[];
  published: ParentCourse[];
} {
  return {
    drafts: courses.filter((course) => course.status !== "published"),
    published: courses.filter((course) => course.status === "published"),
  };
}

export function lessonCountLabel(count: number): string {
  if (!Number.isFinite(count) || count <= 0) return "No lessons yet";
  return count === 1 ? "1 lesson" : `${Math.round(count)} lessons`;
}

/** The API's household zone. The product has no per-parent zone yet, and one zone keeps the server and browser text the same. */
const PARENT_COURSE_ZONE = "America/New_York";

/** A short day such as "Dec 3". Empty when the date cannot be read. */
export function parentCourseDay(iso: string | null | undefined): string {
  if (!iso) return "";
  const moment = new Date(iso);
  if (Number.isNaN(moment.getTime())) return "";
  return new Intl.DateTimeFormat("en-US", { month: "short", day: "numeric", timeZone: PARENT_COURSE_ZONE }).format(
    moment,
  );
}

/** The one-line summary under a course name. */
export function parentCourseLine(course: ParentCourse): string {
  const published = course.status === "published";
  const day = parentCourseDay(published ? course.published_at : course.updated_at);
  const parts = [lessonCountLabel(course.lesson_count), `ages ${course.audience}`];
  if (day) parts.push(`${published ? "published" : "saved"} ${day}`);
  return parts.join(" · ");
}

/** Why a draft has no Delete button, in words a parent can act on. Empty when it can be deleted. */
export function parentDraftNote(course: ParentCourse): string {
  if (course.status === "published" || course.can_delete) return "";
  if (course.published_at) {
    const day = parentCourseDay(course.published_at);
    return `Published${day ? ` ${day}` : " before"}. A later edit took it off the children's list until it is published again.`;
  }
  return course.delete_blocked;
}

export type ParentWeekCounts = {
  sessions: number;
  topics_finished: number;
  stars: number;
  outcomes_shown?: number;
  outcomes_helped?: number;
  depth_rungs?: number;
  blocks_passed: number;
  blocks_revealed: number;
  days_active: number;
};

export type ParentAttention = {
  course_id: string;
  title: string;
  detail: string;
};

export type ParentDashboardChild = {
  student_id: string;
  display_name: string;
  courses_started: number;
  courses_finished: number;
  stars: number;
  finished_topics: number;
  topics_mastered: number;
  topics_fragile: number;
  current_course_id: string | null;
  current_course_title: string;
  current_topic_title: string;
  last_active_at: string | null;
  attention: ParentAttention[];
  week: ParentWeekCounts;
};

export type ParentDashboardActivity = {
  id: string;
  student_id: string;
  student_display_name: string;
  course_id: string;
  course_title: string;
  kc_title: string;
  status: string;
  updated_at: string;
};

/** Household read. It has no chat text and no safety-flag bodies. */
export type ParentDashboardSummary = {
  week_starts_at: string;
  recent: ParentDashboardActivity[];
  children: ParentDashboardChild[];
};

export function childCountLabel(count: number): string {
  if (count <= 0) return "No children linked yet";
  return count === 1 ? "1 child" : `${count} children`;
}

/** The ids to save when a child is ticked or unticked in settings. */
export function toggledIds(current: readonly string[], id: string, on: boolean): string[] {
  const rest = current.filter((item) => item !== id);
  return on ? [...rest, id] : rest;
}

/** A new parent, or one with no children, goes to settings first. */
export function landingPathFor(parent: Pick<Parent, "id" | "child_count">): string {
  return parent.child_count > 0 ? parentHome(parent.id) : parentSettings(parent.id);
}
