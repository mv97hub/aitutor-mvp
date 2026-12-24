/**
 * What a test child can do on this turn.
 * The labels match the buttons in KcLesson. Typing stays off while a choice card is showing.
 */

import { committedButtons } from "./committed-actions.ts";
import { TELL_ME_MORE_LABEL, MOVE_ON_LABEL, goalStartActions } from "./kc-goal-start.ts";
import { canGoDeeper, canStillGoDeeper, curiousQuestions, moveOnTarget, shortOutcome, type KcItemsPayload } from "./kc-items.ts";
import { choiceShowing, lessonComposerVisible } from "./learn-mobile.ts";

export const CONTINUE_LABEL = "No final questions — let's continue!";
export const FINISH_TOPIC_LABEL = "Finish topic";

export const HARNESS_BUTTONS = [TELL_ME_MORE_LABEL, MOVE_ON_LABEL, CONTINUE_LABEL] as const;

export const GOALS_ALWAYS_BUTTONS = [
  { label: "I'm curious", intent: "wonder" },
  { label: "Quiz me", intent: "check" },
  { label: "Get deeper", intent: "deeper" },
  { label: "Help", intent: "again" },
  { label: "Explain", intent: "again" },
  { label: "Say it another way", intent: "again" },
  { label: "Show an example", intent: "example" },
  { label: "I'm stuck", intent: "stuck" },
  { label: "Tell me a fun fact about this", intent: "wonder" },
] as const;

export type HarnessChoice = { id: string; text: string; correct?: boolean };

export type HarnessItems = Pick<
  KcItemsPayload,
  "curiosity_prompts" | "finish_depth" | "goals" | "open_check" | "buttons" | "ready_to_close" | "core_shown" | "core_total"
>;

export type HarnessSession = {
  status: string;
  needs_speech: boolean;
  active_block_type?: string;
  active_substep?: string;
  choice?: { prompt: string; choices: { id: string; text: string }[] } | null;
  actions?: string[] | null;
  items?: HarnessItems | null;
  recipe?: string;
};

export function goalsPlace(session: HarnessSession): string {
  const items = session.items;
  if (!items) return "";
  const depths = (items.goals ?? [])
    .map((goal) => `${goal.id}:${goal.depth_shown || ""}:${goal.status || ""}`)
    .join(",");
  return [
    "goals",
    items.finish_depth || "",
    String(items.core_shown ?? 0),
    items.open_check?.id || "",
    items.ready_to_close ? "1" : "0",
    session.status,
    depths,
  ].join(":");
}

function goalsActions(session: HarnessSession): {
  canType: boolean;
  buttons: string[];
  choices: HarnessChoice[];
} {
  const items = session.items;
  if (!items || session.status === "completed" || session.needs_speech) {
    return { canType: false, buttons: [], choices: [] };
  }
  if (items.open_check?.options?.length) {
    return {
      canType: false,
      buttons: [],
      choices: items.open_check.options.map((text, index) => ({ id: String(index), text })),
    };
  }
  const buttons = [
    ...(items.buttons ?? [])
      .filter((button) => ["save_wonder", "explore_wonder", "continue", "dispute", "retry"].includes(button.intent))
      .map((button) => button.label),
    ...GOALS_ALWAYS_BUTTONS.map((button) => button.label),
    ...curiousQuestions("", items.goals ?? [], items.buttons ?? [], items.curiosity_prompts ?? []),
    "Quiz me with 1 question",
    "Quiz me with 3 questions",
    "Quiz me with 5 questions",
  ];
  for (const goal of items.goals ?? []) {
    buttons.push(`Quiz me on ${shortOutcome(goal.text)}`);
    if (canStillGoDeeper(goal)) buttons.push(`I want to get deeper on ${goal.text}`);
    if (canGoDeeper(goal, items.finish_depth)) buttons.push(`Get deeper: ${goal.text}`);
    const next = moveOnTarget(items.goals ?? [], items.finish_depth, goal.id);
    const nextGoal = (items.goals ?? []).find((row) => row.id === next?.id);
    if (nextGoal && !buttons.includes(`Move on: ${nextGoal.text}`)) buttons.push(`Move on: ${nextGoal.text}`);
  }
  if (items.ready_to_close) {
    buttons.push(FINISH_TOPIC_LABEL);
  }
  return { canType: true, buttons, choices: [] };
}

export function availableActions(session: HarnessSession): {
  canType: boolean;
  buttons: string[];
  choices: HarnessChoice[];
} {
  if (session.items || session.recipe === "item_walk") return goalsActions(session);
  const choosing = choiceShowing({
    hasChoice: Boolean(session.choice && session.choice.choices.length > 0),
    status: session.status,
    needsSpeech: session.needs_speech,
    settled: false,
  });
  const buttons = [
    ...goalStartActions({
      status: session.status,
      needsSpeech: session.needs_speech,
      blockType: session.active_block_type,
      substep: session.active_substep,
      choosing,
    }),
  ];
  const composerOpen = session.status !== "completed" && !session.needs_speech;
  if (composerOpen && session.active_block_type === "explanation" && !choosing) {
    if (session.active_substep === "summary_check") buttons.push(CONTINUE_LABEL);
    else buttons.push(TELL_ME_MORE_LABEL, MOVE_ON_LABEL);
  }
  const canType = lessonComposerVisible({
    status: session.status,
    needsSpeech: session.needs_speech,
    choosing,
    hideWhileChoosing: true,
  });
  const choices = choosing
    ? (session.choice?.choices ?? []).map((choice) => ({ id: choice.id, text: choice.text }))
    : [];
  const projected = committedButtons(session.actions);
  if (projected !== null) return { canType, buttons: projected, choices };
  return { canType, buttons, choices };
}
