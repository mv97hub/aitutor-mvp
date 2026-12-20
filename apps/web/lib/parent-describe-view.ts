/**
 * What the Describe step shows when the page opens.
 * No model call and no network call.
 */

import type { DescribeCard } from "./parent-builder.ts";
import { PARENT_COURSE_AGES, parentCourseAges } from "./parent.ts";

export type DescribeView = "ask" | "read" | "brief" | "questions" | "standards" | "ready" | "form";

export type DescribeSnapshot = {
  message: string;
  understood: boolean;
  phase: string;
  brief: string;
  questions: readonly string[];
  answers: readonly { question: string; answer: string }[];
  pipelineStage: string;
  description: string;
  syllabus: string;
};

function pendingQuestions(state: DescribeSnapshot): string[] {
  return state.questions.filter((question) => {
    const answered = state.answers.some((item) => item.question === question && item.answer.trim());
    return !answered;
  });
}

/**
 * What to show from the saved course. A closed page resumes a read or a brief.
 * A recorded failure stays on the form and does not start another call.
 */
export function describeResume(state: DescribeSnapshot): DescribeView {
  if (state.brief.trim() && pendingQuestions(state).length > 0) return "questions";
  if (state.brief.trim() && state.pipelineStage === "standards") return "standards";
  if (state.brief.trim()) return "ready";
  if (state.understood && state.phase === "form") return "form";
  if (state.understood) return "brief";
  if (state.phase === "form") return "form";
  if (state.message.trim() && state.phase === "reading") return "read";
  if (state.description.trim() || state.syllabus.trim()) return "form";
  return "ask";
}

/** The age band on the card. The model does not choose it. */
export function audienceFromChild(
  ageBand: string | null | undefined,
  fallback: string,
): { audience: string; fromProfile: boolean } {
  const band = (ageBand ?? "").trim();
  if ((PARENT_COURSE_AGES as readonly string[]).includes(band)) return { audience: band, fromProfile: true };
  return { audience: parentCourseAges(fallback), fromProfile: false };
}

function sameText(left: string, right: string): boolean {
  return left.replace(/\s+/g, " ").trim() === right.replace(/\s+/g, " ").trim();
}

/** The brief still matches the card it was written for. An empty card is not stale. */
export function briefIsStale(
  brief: string,
  card: DescribeCard | null | undefined,
  current: { title: string; goal: string; audience: string; interests: string },
): boolean {
  if (!brief.trim() || !card) return false;
  if (!card.title.trim() && !card.goal.trim()) return false;
  return (
    !sameText(card.title, current.title) ||
    !sameText(card.goal, current.goal) ||
    card.audience !== current.audience ||
    !sameText(card.interests, current.interests)
  );
}

export function describeGreeting(childName: string | null | undefined): string {
  const name = (childName ?? "").trim();
  if (name) {
    return `What should ${name} be able to do at the end? A sentence or two is enough. You can also paste a syllabus.`;
  }
  return "What should your child be able to do at the end? A sentence or two is enough. You can also paste a syllabus.";
}
