/** Creator labels for a goals course. Disabled is a course that was once ready. */

export type CourseStatus = "Draft" | "Ready" | "Disabled";

export function courseStatus(course: { ready: boolean; published_at?: string | null }): CourseStatus {
  if (course.ready) return "Ready";
  if (course.published_at) return "Disabled";
  return "Draft";
}

export function courseStatusClass(status: CourseStatus): string {
  return `kc-status is-${status.toLowerCase()}`;
}
