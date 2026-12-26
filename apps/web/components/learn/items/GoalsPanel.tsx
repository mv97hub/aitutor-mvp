"use client";

import { useState } from "react";

import {
  DEPTH_LEVELS,
  currentDepthLevel,
  depthHintText,
  depthReachedLabel,
  depthSubtitle,
  effectiveActiveGoalId,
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
  mode?: "coach" | "check";
};

function DepthBar({
  goal,
  finishDepth,
  openLevel,
  onPick,
}: {
  goal: KcItemGoal;
  finishDepth?: string;
  openLevel: DepthLevel | null;
  onPick: (level: DepthLevel, label: string) => void;
}) {
  const current = currentDepthLevel(goal);
  const nextOpen = nextOpenDepthLevel(goal);
  return (
    <div className="il-depth-bar" role="group" aria-label={`Progress to mastery: ${depthReachedLabel(goal)}`}>
      {DEPTH_LEVELS.map(({ word, label, subtitle }) => {
        const shown = levelIsShown(goal, word);
        const isTarget = finishDepth === word;
        const isOpen = openLevel === word;
        const classes = [
          shown ? "is-filled" : "",
          current === word ? "is-current" : "",
          nextOpen === word ? "is-ready" : "",
          isTarget ? "is-target" : "",
          isOpen ? "is-open" : "",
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
            aria-expanded={!shown ? isOpen : undefined}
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
  activeGoalId,
  startAt = 1,
  onSelectGoal,
  onReachLevel,
}: {
  goals: KcItemGoal[];
  finishDepth?: string;
  activeGoalId?: string;
  startAt?: number;
  onSelectGoal?: (goalId: string) => void;
  onReachLevel?: (request: ReachLevelRequest) => void;
}) {
  const [notice, setNotice] = useState("");
  const [preview, setPreview] = useState<{ goalId: string; level: DepthLevel; label: string } | null>(null);
  const selectable = Boolean(onSelectGoal);
  return (
    <ul className="il-goal-cards">
      {goals.map((goal, index) => {
        const met = finishDepthMet(goal, finishDepth);
        const active = Boolean(activeGoalId && goal.id === activeGoalId);
        const openForGoal = preview && preview.goalId === goal.id ? preview : null;
        const classes = [
          "il-goal-card",
          met ? "is-done" : "",
          active ? "is-active" : "",
          selectable ? "is-selectable" : "",
        ]
          .filter(Boolean)
          .join(" ");
        return (
          <li
            key={goal.id}
            className={classes}
            onClick={
              onSelectGoal
                ? (event) => {
                    const target = event.target as HTMLElement | null;
                    if (target?.closest("button, a, input, [role='button'], .il-depth-bar, .il-depth-popover")) {
                      return;
                    }
                    if (window.getSelection()?.toString().trim()) {
                      return;
                    }
                    onSelectGoal(goal.id);
                  }
                : undefined
            }
          >
            <span className="il-goal-num" aria-hidden="true">
              {startAt + index}
            </span>
            <div>
              {onSelectGoal ? (
                <button
                  type="button"
                  className="il-goal-head il-goal-select-btn"
                  aria-pressed={active}
                  onClick={() => onSelectGoal(goal.id)}
                >
                  <strong>{goal.text}</strong>
                  {active ? <span className="il-goal-active-tag">Working on now</span> : null}
                </button>
              ) : (
                <div className="il-goal-head">
                  <strong>{goal.text}</strong>
                  {active ? <span className="il-goal-active-tag">Working on now</span> : null}
                </div>
              )}
              <DepthBar
                goal={goal}
                finishDepth={finishDepth}
                openLevel={openForGoal?.level ?? null}
                onPick={(level, label) => {
                  if (levelIsShown(goal, level)) {
                    setPreview(null);
                    setNotice(`${label} is complete`);
                    return;
                  }
                  setNotice("");
                  if (!onReachLevel) return;
                  setPreview((current) =>
                    current && current.goalId === goal.id && current.level === level
                      ? null
                      : { goalId: goal.id, level, label },
                  );
                }}
              />
              {openForGoal ? (
                <div className="il-depth-popover" role="region" aria-label={`${openForGoal.label} preview`}>
                  <div className="il-depth-popover-head">
                    <strong>
                      {openForGoal.label} · {depthSubtitle(openForGoal.level)}
                    </strong>
                    <button
                      type="button"
                      className="il-depth-popover-close"
                      aria-label="Close level preview"
                      onClick={() => setPreview(null)}
                    >
                      ×
                    </button>
                  </div>
                  <p>{depthHintText(goal, openForGoal.level)}</p>
                  <div className="il-depth-popover-actions">
                    <button
                      type="button"
                      className="il-depth-action is-primary"
                      onClick={() => {
                        const req = openForGoal;
                        setPreview(null);
                        onReachLevel?.({ goal, level: req.level, label: req.label, mode: "coach" });
                      }}
                    >
                      Coach me through it
                    </button>
                    <button
                      type="button"
                      className="il-depth-action"
                      onClick={() => {
                        const req = openForGoal;
                        setPreview(null);
                        onReachLevel?.({ goal, level: req.level, label: req.label, mode: "check" });
                      }}
                    >
                      Test me with a challenge
                    </button>
                  </div>
                </div>
              ) : null}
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
  selectedGoalId,
  onSelectGoal,
  onReachLevel,
  onFinish,
  finishDisabled = false,
  embedded = false,
}: {
  items: KcItemsPayload;
  selectedGoalId?: string | null;
  onSelectGoal?: (goalId: string) => void;
  onReachLevel?: (request: ReachLevelRequest) => void;
  onFinish?: () => void;
  finishDisabled?: boolean;
  embedded?: boolean;
}) {
  const [legendOpen, setLegendOpen] = useState(false);
  const core = items.goals.filter((goal) => goal.priority !== "stretch");
  const extras = items.goals.filter((goal) => goal.priority === "stretch");
  const finish = finishDepthLabel(items.finish_depth);
  const hint = finishDepthHint(items.goals, items.finish_depth, items.core_shown, items.core_total);
  const done = items.core_shown || 0;
  const total = items.core_total || core.length;
  const activeGoalId = effectiveActiveGoalId(items, selectedGoalId);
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
          <button
            type="button"
            className={legendOpen ? "il-legend-toggle is-open" : "il-legend-toggle"}
            aria-label="How levels work"
            aria-expanded={legendOpen}
            title="How levels work"
            onClick={() => setLegendOpen((open) => !open)}
          >
            ?
          </button>
        </div>
        {legendOpen ? (
          <div className="il-depth-legend" role="note" aria-label="How levels work">
            <ul>
              <li>
                <strong>Basic (Big Picture):</strong> Share the main idea in your own words or pass a quick check.
              </li>
              <li>
                <strong>Deeper (Why &amp; Use):</strong> Explain why it works or apply it to a new situation.
              </li>
              <li>
                <strong>Expert (Limits &amp; Teach):</strong> Spot when a rule breaks, catch a common mistake, or teach it clearly.
              </li>
            </ul>
            <p>Explain ideas in chat or answer scenario quick checks to level up — tap any level to jump in.</p>
          </div>
        ) : null}
        {hint ? <p className="il-finish-depth">{hint}</p> : null}
      </div>
      <GoalRows
        goals={core}
        finishDepth={items.finish_depth}
        activeGoalId={activeGoalId}
        onSelectGoal={onSelectGoal}
        onReachLevel={onReachLevel}
      />
      {extras.length ? (
        <>
          <h3>Optional extras</h3>
          <GoalRows
            goals={extras}
            finishDepth={items.finish_depth}
            activeGoalId={activeGoalId}
            startAt={core.length + 1}
            onSelectGoal={onSelectGoal}
            onReachLevel={onReachLevel}
          />
        </>
      ) : null}
      <p className="il-goals-tap">Tap any level to see what it covers and jump right in.</p>
      {items.ready_to_close && !items.finished && onFinish ? (
        <button
          type="button"
          className="il-finish il-chip-btn il-goals-finish"
          disabled={finishDisabled}
          onClick={() => onFinish()}
        >
          Finish topic
        </button>
      ) : null}
    </section>
  );
}
