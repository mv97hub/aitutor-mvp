import {
  finishDepthLabel,
  isPlaceholderQuestion,
  type KcItemsPayload,
} from "./kc-items.ts";
import {
  CHALLENGES,
  LENGTHS,
  TONES,
  asOverlay,
  readBlock,
  readChild,
  showDepth,
  type Overlay,
  type TutorConfigSlice,
} from "./session-levers.ts";
import type { Student } from "./types.ts";

const CHILD_BASE = {
  response_length: "balanced",
  challenge_appetite: "steady",
  communication_tone: "warm_and_encouraging",
};

function optionLabel(options: readonly (readonly [string, string])[], value: string): string {
  return options.find(([id]) => id === value)?.[1] ?? value;
}

function coreCounts(items: KcItemsPayload): { shown: number; total: number } {
  const shownFromGoals = items.goals.filter(
    (goal) => goal.priority !== "stretch" && (goal.status === "shown" || goal.status === "shown_with_help"),
  ).length;
  const total = items.core_total || items.goals.filter((goal) => goal.priority !== "stretch").length;
  return { shown: Math.max(items.core_shown || 0, shownFromGoals), total };
}

export function keySuccessSummary(items: KcItemsPayload): string {
  const { shown, total } = coreCounts(items);
  const finish = finishDepthLabel(items.finish_depth);
  if (finish) return `${shown} of ${total} at ${finish}`;
  return `${shown} of ${total} outcomes`;
}

export function wonderJarSummary(items: KcItemsPayload): string {
  const count = (items.wonders ?? []).filter((wonder) => !isPlaceholderQuestion(wonder.text)).length;
  if (!count) return "No saved questions yet";
  if (count === 1) return "1 saved question";
  return `${count} saved questions`;
}

export function chatProgressSummary(items: KcItemsPayload): string {
  const { shown, total } = coreCounts(items);
  return `${shown} of ${total} outcomes`;
}

export function savedChildLevers(learner: Student | null): {
  response_length: string;
  challenge_appetite: string;
  communication_tone: string;
} {
  return {
    response_length: learner?.response_length || learner?.child_profile?.response_length || CHILD_BASE.response_length,
    challenge_appetite:
      learner?.challenge_appetite || learner?.child_profile?.challenge_appetite || CHILD_BASE.challenge_appetite,
    communication_tone:
      learner?.communication_tone || learner?.child_profile?.communication_tone || CHILD_BASE.communication_tone,
  };
}

export function tutorSummary(input: {
  overlay: Overlay | unknown;
  learner: Student | null;
  tutorConfig?: TutorConfigSlice | null;
  blockType: string;
}): string {
  const overlay = asOverlay(input.overlay);
  const saved = savedChildLevers(input.learner);
  const parts = [
    optionLabel(LENGTHS, readChild(overlay, saved.response_length, "response_length")),
  ];
  if (showDepth(input.blockType)) {
    parts.push(String(Number(readBlock(overlay, input.tutorConfig, input.blockType, "explanation_depth") || 1)));
  }
  parts.push(
    optionLabel(CHALLENGES, readChild(overlay, saved.challenge_appetite, "challenge_appetite")),
    optionLabel(TONES, readChild(overlay, saved.communication_tone, "communication_tone")),
  );
  return parts.join(" · ");
}

export function sessionBlockType(session: {
  recipe?: string;
  active_block_type?: string | null;
} | null): string {
  if (!session) return "";
  if (session.recipe === "item_walk") return session.active_block_type || "explanation";
  return session.active_block_type || "";
}
