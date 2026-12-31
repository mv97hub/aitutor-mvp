"use client";

import { useEffect, useId, useRef, useState } from "react";
import { createPortal } from "react-dom";

import {
  DEPTH_LEVELS,
  currentDepthLevel,
  depthHintText,
  depthReachedLabel,
  depthSubtitle,
  effectiveActiveGoalId,
  finishDepthHint,
  lessonProgressLine,
  finishDepthLabel,
  finishDepthMet,
  levelIsShown,
  nextOpenDepthLevel,
  type DepthLevel,
  type KcItemGoal,
  type KcItemsPayload,
} from "@/lib/kc-items";
import { videoLinkLabel, videoLinksFrom } from "@/lib/video-links";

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

function finishDepthHelpLine(finish: string): string {
  if (finish === "Expert") {
    return "This topic counts a goal when it reaches Expert.";
  }
  if (finish) {
    return `This topic counts a goal when it reaches the finish depth. Here that is ${finish}. Going on to Expert is optional.`;
  }
  return "This topic counts a goal when it reaches the finish depth. Going on to Expert is optional.";
}

function LevelsHelpDialog({
  finish,
  onClose,
}: {
  finish: string;
  onClose: () => void;
}) {
  const titleId = useId();
  const closeRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    closeRef.current?.focus();
    function onKey(event: KeyboardEvent) {
      if (event.key !== "Escape") return;
      event.preventDefault();
      event.stopPropagation();
      onClose();
    }
    window.addEventListener("keydown", onKey, true);
    return () => window.removeEventListener("keydown", onKey, true);
  }, [onClose]);

  return createPortal(
    <div className="il-levels-help-backdrop" role="presentation" onMouseDown={onClose}>
      <div
        className="il-levels-help"
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        onMouseDown={(event) => event.stopPropagation()}
      >
        <header className="il-levels-help-head">
          <div>
            <h2 id={titleId}>How levels work</h2>
            <p>Each Topic Goal has three levels. A filled level is complete.</p>
          </div>
          <button ref={closeRef} type="button" className="il-levels-help-close" onClick={onClose}>
            Close
          </button>
        </header>
        <div className="il-levels-help-body">
          <div className="il-levels-help-path" aria-hidden="true">
            <div className="il-levels-help-rung is-basic">
              <strong>Basic</strong>
              <span>Big Picture</span>
            </div>
            <span className="il-levels-help-arrow">→</span>
            <div className="il-levels-help-rung is-deeper">
              <strong>Deeper</strong>
              <span>Why & Use</span>
            </div>
            <span className="il-levels-help-arrow">→</span>
            <div className="il-levels-help-rung is-expert">
              <strong>Expert</strong>
              <span>Limits & Teach</span>
            </div>
          </div>
          <article className="il-levels-help-level">
            <h3>Basic · Big Picture</h3>
            <p>
              <strong>Complete means</strong> you can name the main idea and its key parts.
            </p>
            <p>
              <strong>To get there</strong> say the main idea in your own words, or pass a Basic quick check. A yes or
              no, a guess, or repeating the tutor does not count.
            </p>
          </article>
          <article className="il-levels-help-level">
            <h3>Deeper · Why & Use</h3>
            <p>
              <strong>Complete means</strong> you can explain why it works or use it in a new situation.
            </p>
            <p>
              <strong>To get there</strong> say why, predict what happens, or try a new case, then send your answer. A
              recall question stays at Basic, even if you get it right.
            </p>
          </article>
          <article className="il-levels-help-level">
            <h3>Expert · Limits & Teach</h3>
            <p>
              <strong>Complete means</strong> you can handle the hard edges of the idea.
            </p>
            <p>
              <strong>To get there</strong> spot when the simple rule breaks, catch a common mistake, or teach the idea
              clearly.
            </p>
          </article>
          <div className="il-levels-help-progress">
            <h3>How to move up</h3>
            <ol>
              <li>Tap a level that is not done yet. It shows what that level covers.</li>
              <li>Choose Coach me through it, or Test me with a challenge.</li>
              <li>Start with Basic, then Deeper, then Expert. If you tap a later level, the tutor first checks the level just below.</li>
              <li>{finishDepthHelpLine(finish)}</li>
            </ol>
          </div>
        </div>
        <footer className="il-levels-help-foot">
          <button type="button" className="il-levels-help-close" onClick={onClose}>
            Close
          </button>
        </footer>
      </div>
    </div>,
    document.body,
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
  videoLinks,
}: {
  items: KcItemsPayload;
  selectedGoalId?: string | null;
  onSelectGoal?: (goalId: string) => void;
  onReachLevel?: (request: ReachLevelRequest) => void;
  onFinish?: () => void;
  finishDisabled?: boolean;
  embedded?: boolean;
  videoLinks?: unknown;
}) {
  const [helpOpen, setHelpOpen] = useState(false);
  const helpButtonRef = useRef<HTMLButtonElement>(null);

  function closeHelp() {
    setHelpOpen(false);
    helpButtonRef.current?.focus();
  }
  const core = items.goals.filter((goal) => goal.priority !== "stretch");
  const extras = items.goals.filter((goal) => goal.priority === "stretch");
  const finish = finishDepthLabel(items.finish_depth);
  const hint = finishDepthHint(items.goals, items.finish_depth, items.core_shown, items.core_total);
  const progressLine = lessonProgressLine(items);
  const activeGoalId = effectiveActiveGoalId(items, selectedGoalId);
  const links = videoLinksFrom(videoLinks);
  return (
    <section className="il-panel il-goals-panel" aria-label="Topic Goals">
      {embedded ? null : <h2>Topic Goals</h2>}
      {links.length ? (
        <p className="il-video-links">
          {links.map((url, index) => (
            <a key={url} href={url} target="_blank" rel="noopener noreferrer">
              {links.length === 1 ? videoLinkLabel(url) : `${videoLinkLabel(url)} ${index + 1}`}
            </a>
          ))}
        </p>
      ) : null}
      <div className="il-goals-banner">
        <p className="il-goals-question">{items.big_question}</p>
        <div className="il-goals-meta">
          {finish ? <span className="il-goals-chip">Finish depth · {finish}</span> : null}
          <span className="il-goals-chip">
            {progressLine}
          </span>
          <button
            ref={helpButtonRef}
            type="button"
            className={helpOpen ? "il-legend-toggle is-open" : "il-legend-toggle"}
            aria-label="How levels work"
            aria-haspopup="dialog"
            aria-expanded={helpOpen}
            title="How levels work"
            onClick={() => setHelpOpen(true)}
          >
            ?
          </button>
        </div>
        {helpOpen ? <LevelsHelpDialog finish={finish} onClose={closeHelp} /> : null}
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
