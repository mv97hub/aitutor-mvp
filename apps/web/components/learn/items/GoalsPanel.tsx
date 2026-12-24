"use client";

import { useState } from "react";

import {
  DEPTH_LEVELS,
  currentDepthLevel,
  depthReachedLabel,
  finishDepthHint,
  finishDepthLabel,
  finishDepthMet,
  levelIsShown,
  nextOpenDepthLevel,
  type DepthLevel,
  type KcItemGoal,
  type KcItemsPayload,
} from "@/lib/kc-items";

export type ReachLevelRequest = {
  goal: KcItemGoal;
  level: DepthLevel;
  label: string;
};

function DepthBar({
  goal,
  onPick,
}: {
  goal: KcItemGoal;
  onPick: (level: DepthLevel, label: string) => void;
}) {
  const current = currentDepthLevel(goal);
  const nextOpen = nextOpenDepthLevel(goal);
  return (
    <div className="il-depth-bar" role="group" aria-label={`Progress to mastery: ${depthReachedLabel(goal)}`}>
      {DEPTH_LEVELS.map(({ word, label }) => {
        const shown = levelIsShown(goal, word);
        const classes = [
          shown ? "is-filled" : "",
          current === word ? "is-current" : "",
          nextOpen === word ? "is-ready" : "",
        ]
          .filter(Boolean)
          .join(" ");
        return (
          <button
            key={word}
            type="button"
            className={classes || undefined}
            aria-pressed={current === word}
            aria-label={
              shown ? `${label}, complete` : nextOpen === word ? `${label}, ready to tap` : `${label}, not yet shown`
            }
            onClick={() => onPick(word, label)}
          >
            {label}
          </button>
        );
      })}
    </div>
  );
}

function GoalRows({
  goals,
  finishDepth,
  onReachLevel,
}: {
  goals: KcItemGoal[];
  finishDepth?: string;
  onReachLevel?: (request: ReachLevelRequest) => void;
}) {
  const [notice, setNotice] = useState("");
  return (
    <ul>
      {goals.map((goal) => {
        const met = finishDepthMet(goal, finishDepth);
        return (
          <li key={goal.id}>
            <strong>{goal.text}</strong>
            <DepthBar
              goal={goal}
              onPick={(level, label) => {
                if (levelIsShown(goal, level)) {
                  setNotice(`${label} is complete`);
                  return;
                }
                setNotice("");
                onReachLevel?.({ goal, level, label });
              }}
            />
            {met ? <span className="il-goal-met">Finish depth met</span> : null}
          </li>
        );
      })}
      {notice ? (
        <li className="il-level-note" role="status">
          {notice}
        </li>
      ) : null}
    </ul>
  );
}

export function GoalsPanel({
  items,
  onReachLevel,
  embedded = false,
}: {
  items: KcItemsPayload;
  onReachLevel?: (request: ReachLevelRequest) => void;
  embedded?: boolean;
}) {
  const core = items.goals.filter((goal) => goal.priority !== "stretch");
  const extras = items.goals.filter((goal) => goal.priority === "stretch");
  const finish = finishDepthLabel(items.finish_depth);
  const hint = finishDepthHint(items.goals, items.finish_depth, items.core_shown, items.core_total);
  return (
    <section className="il-panel il-goals-panel" aria-label="Key success">
      {embedded ? null : <h2>Key success</h2>}
      <p className="il-goals-question">{items.big_question}</p>
      {finish ? <p className="il-finish-depth">Finish depth: {finish}</p> : null}
      {hint ? <p className="il-finish-depth">{hint}</p> : null}
      <GoalRows goals={core} finishDepth={items.finish_depth} onReachLevel={onReachLevel} />
      {extras.length ? (
        <>
          <h3>Optional extras</h3>
          <GoalRows goals={extras} finishDepth={items.finish_depth} onReachLevel={onReachLevel} />
        </>
      ) : null}
    </section>
  );
}
