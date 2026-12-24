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
  finishDepth,
  onPick,
}: {
  goal: KcItemGoal;
  finishDepth?: string;
  onPick: (level: DepthLevel, label: string) => void;
}) {
  const current = currentDepthLevel(goal);
  const nextOpen = nextOpenDepthLevel(goal);
  return (
    <div className="il-depth-bar" role="group" aria-label={`Progress to mastery: ${depthReachedLabel(goal)}`}>
      {DEPTH_LEVELS.map(({ word, label, subtitle }) => {
        const shown = levelIsShown(goal, word);
        const isTarget = finishDepth === word;
        const classes = [
          shown ? "is-filled" : "",
          current === word ? "is-current" : "",
          nextOpen === word ? "is-ready" : "",
          isTarget ? "is-target" : "",
        ]
          .filter(Boolean)
          .join(" ");
        const statusText = shown ? "complete" : nextOpen === word ? "ready to tap" : "not yet shown";
        const targetText = isTarget ? ", finish target" : "";
        return (
          <button
            key={word}
            type="button"
            className={classes || undefined}
            aria-pressed={current === word}
            aria-label={`${label} (${subtitle}), ${statusText}${targetText}`}
            onClick={() => onPick(word, label)}
          >
            <span className="il-depth-title">{label}</span>
            <span className="il-depth-sub">{subtitle}</span>
          </button>
        );
      })}
    </div>
  );
}

function GoalRows({
  goals,
  finishDepth,
  startAt = 1,
  onReachLevel,
}: {
  goals: KcItemGoal[];
  finishDepth?: string;
  startAt?: number;
  onReachLevel?: (request: ReachLevelRequest) => void;
}) {
  const [notice, setNotice] = useState("");
  return (
    <ul className="il-goal-cards">
      {goals.map((goal, index) => {
        const met = finishDepthMet(goal, finishDepth);
        return (
          <li key={goal.id} className={met ? "il-goal-card is-done" : "il-goal-card"}>
            <span className="il-goal-num" aria-hidden="true">
              {startAt + index}
            </span>
            <div>
              <strong>{goal.text}</strong>
              <DepthBar
                goal={goal}
                finishDepth={finishDepth}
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
            </div>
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
  const done = items.core_shown || 0;
  const total = items.core_total || core.length;
  return (
    <section className="il-panel il-goals-panel" aria-label="Topic Goals">
      {embedded ? null : <h2>Topic Goals</h2>}
      <div className="il-goals-banner">
        <p className="il-goals-question">{items.big_question}</p>
        <div className="il-goals-meta">
          {finish ? <span className="il-goals-chip">Finish depth · {finish}</span> : null}
          <span className="il-goals-chip">
            {done} of {total} done
          </span>
        </div>
        {hint ? <p className="il-finish-depth">{hint}</p> : null}
      </div>
      <GoalRows goals={core} finishDepth={items.finish_depth} onReachLevel={onReachLevel} />
      {extras.length ? (
        <>
          <h3>Optional extras</h3>
          <GoalRows
            goals={extras}
            finishDepth={items.finish_depth}
            startAt={core.length + 1}
            onReachLevel={onReachLevel}
          />
        </>
      ) : null}
      <p className="il-goals-tap">Tap a level that is not done yet. It fills your answer.</p>
    </section>
  );
}
