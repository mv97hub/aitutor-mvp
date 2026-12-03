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
