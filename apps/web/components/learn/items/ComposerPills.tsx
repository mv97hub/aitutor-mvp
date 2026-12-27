"use client";

import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";

import {
  canStillGoDeeper,
  checkLevelLine,
  curiousQuestions,
  depthSubtitle,
  finishDepthLabel,
  nextOpenDepthLevel,
  quizFillLine,
  reachLevelLine,
  shortGoalLabel,
  shortOutcome,
  understandLines,
  type KcItemGoal,
  type KcNextStep,
} from "@/lib/kc-items";

export type ComposerFill = {
  text: string;
  intent: string;
  itemId?: string;
  depth?: string;
  ask?: boolean;
};

type MenuId = "next" | "curious" | "quiz" | "help" | "understand" | "show";

const HELP_LINES = [
  { label: "Say it another way", intent: "again" },
  { label: "Show an example", intent: "example" },
  { label: "I'm stuck", intent: "stuck" },
] as const;

const QUIZ_COUNTS = [1, 3, 5] as const;

type MenuBox = {
  left: number;
  width: number;
  bottom: number;
  maxHeight: number;
};

export function ComposerPills({
  disabled,
  bigQuestion,
  topicTitle = "",
  curiosityPrompts = [],
  showMe = [],
  goals,
  activeGoalId,
  nextSteps = [],
  tutorButtons,
  quizOpen,
  canFinish = false,
  onFill,
  onFinish,
  onNextStep,
}: {
  disabled: boolean;
  bigQuestion: string;
  topicTitle?: string;
  curiosityPrompts?: string[];
  showMe?: { label: string; text: string; intent: string; free_edit?: boolean }[];
  goals: KcItemGoal[];
  activeGoalId?: string;
  nextSteps?: KcNextStep[];
  tutorButtons: { intent: string; label: string }[];
  quizOpen: boolean;
  canFinish?: boolean;
  onFill: (fill: ComposerFill) => void;
  onFinish?: () => void;
  onNextStep?: (step: KcNextStep) => void;
}) {
  const [open, setOpen] = useState<MenuId | null>(null);
  const [box, setBox] = useState<MenuBox | null>(null);
  const [mounted, setMounted] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);
  const menuRef = useRef<HTMLDivElement>(null);
  const liftedForMenu = useRef(false);
  const questions = curiousQuestions(bigQuestion, goals, tutorButtons, curiosityPrompts, topicTitle);
  const deeperGoals = goals.filter((goal) => canStillGoDeeper(goal));
  const understand = understandLines(bigQuestion, goals);
  const visibleNextSteps = quizOpen ? [] : nextSteps;
  const focusGoal =
    deeperGoals.find((goal) => goal.id === activeGoalId) ?? deeperGoals[0] ?? goals[0] ?? null;
  const focusNextLevel = focusGoal ? nextOpenDepthLevel(focusGoal) : "";
  const focusNextLabel = finishDepthLabel(focusNextLevel);
  const focusNextSub = depthSubtitle(focusNextLevel);

  useEffect(() => {
    setMounted(true);
  }, []);

  useEffect(() => {
    if (open === "next" && visibleNextSteps.length === 0) {
      setOpen(null);
    }
  }, [open, visibleNextSteps.length]);

  useLayoutEffect(() => {
    if (!open) {
      setBox(null);
      return;
    }
    function place() {
      const root = rootRef.current;
      const composer = root?.closest(".il-composer-box") ?? root;
      if (!composer) return;
      const rect = composer.getBoundingClientRect();
      const gap = 6;
      const topRoom = Math.max(96, rect.top - 12);
      setBox({
        left: Math.max(8, rect.left),
        width: Math.min(rect.width, window.innerWidth - 16),
        bottom: window.innerHeight - rect.top + gap,
        maxHeight: Math.min(280, topRoom),
      });
    }
    place();
    window.addEventListener("resize", place);
    window.addEventListener("scroll", place, true);
    return () => {
      window.removeEventListener("resize", place);
      window.removeEventListener("scroll", place, true);
    };
  }, [open]);

  useLayoutEffect(() => {
    const root = rootRef.current;
    const lesson = root?.closest(".il-lesson");
    const thread = lesson?.querySelector<HTMLElement>(".il-thread");
    if (!open) {
      liftedForMenu.current = false;
      if (thread) thread.style.paddingBottom = "";
      return;
    }
    if (!box || liftedForMenu.current || !lesson || !thread) return;
    const menu = menuRef.current;
    if (!menu) return;
    const scroll = lesson.querySelector<HTMLElement>(":scope > .il-lesson-scroll");
    const scroller =
      scroll && getComputedStyle(scroll).display !== "contents" ? scroll : (lesson as HTMLElement);
    const menuHeight = Math.ceil(menu.getBoundingClientRect().height) + 12;
    thread.style.paddingBottom = `${menuHeight}px`;
    scroller.scrollTop = scroller.scrollHeight;
    liftedForMenu.current = true;
  }, [open, box]);

  useEffect(() => {
    if (!open) return;
    function onPointer(event: MouseEvent) {
      const target = event.target as Node;
      if (rootRef.current?.contains(target) || menuRef.current?.contains(target)) return;
      setOpen(null);
    }
    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape") setOpen(null);
    }
    document.addEventListener("mousedown", onPointer);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onPointer);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  function fill(next: ComposerFill) {
    setOpen(null);
    onFill(next);
  }

  function pickNextStep(step: KcNextStep) {
    setOpen(null);
    if (onNextStep) {
      onNextStep(step);
      return;
    }
    onFill({
      text: step.prompt,
      intent: step.intent,
      itemId: step.item_id,
      depth: step.depth,
    });
  }

  const menu =
    open && box && mounted
      ? createPortal(
          <div
            ref={menuRef}
            className="il-composer-menu"
            role="menu"
            aria-label={menuLabel(open)}
            style={{
              left: box.left,
              width: box.width,
              bottom: box.bottom,
              maxHeight: box.maxHeight,
            }}
          >
            {open === "next"
              ? visibleNextSteps.map((step) => {
                  const targetName = shortGoalLabel(goals, step.item_id);
                  return (
                    <button
                      key={`${step.kind}-${step.item_id}-${step.depth}`}
                      type="button"
                      role="menuitem"
                      className="il-menu-step"
                      disabled={disabled}
                      onClick={() => pickNextStep(step)}
                    >
                      <span className="il-menu-step-label">{step.label}</span>
                      {targetName ? <span className="il-menu-step-target">{targetName}</span> : null}
                    </button>
                  );
                })
              : null}
            {open === "curious" ? (
              <>
                {questions.map((question) => (
                  <button
                    key={question}
                    type="button"
                    role="menuitem"
                    disabled={disabled}
                    onClick={() => fill({ text: question, intent: "wonder" })}
                  >
                    {question}
                  </button>
                ))}
                <button
                  type="button"
                  role="menuitem"
                  className="il-composer-own"
                  disabled={disabled}
                  onClick={() => fill({ text: "", intent: "wonder", ask: true })}
                >
                  I'll type my own question
                </button>
              </>
            ) : null}
            {open === "quiz" ? (
              <>
                {focusGoal && focusNextLevel && focusNextLabel ? (
                  <button
                    type="button"
                    role="menuitem"
                    className="il-menu-step"
                    disabled={disabled}
                    onClick={() =>
                      fill({
                        text: checkLevelLine(focusNextLabel, focusGoal.text),
                        intent: "check",
                        itemId: focusGoal.id,
                        depth: focusNextLevel,
                      })
                    }
                  >
                    <span className="il-menu-step-label">
                      Next level check: {focusNextLabel}
                      {focusNextSub ? ` (${focusNextSub})` : ""}
                    </span>
                    <span className="il-menu-step-target">{shortOutcome(focusGoal.text)}</span>
                  </button>
                ) : null}
                {QUIZ_COUNTS.map((count) => (
                  <button
                    key={count}
                    type="button"
                    role="menuitem"
                    disabled={disabled}
                    onClick={() =>
                      fill({
                        text: quizFillLine(count),
                        intent: "check",
                      })
                    }
                  >
                    {count === 1 ? "1 question" : `${count} questions`}
                  </button>
                ))}
              </>
            ) : null}
            {open === "help"
              ? HELP_LINES.map((line) => (
                  <button
                    key={line.intent}
                    type="button"
                    role="menuitem"
                    disabled={disabled}
                    onClick={() => fill({ text: line.label, intent: line.intent })}
                  >
                    {line.label}
                  </button>
                ))
              : null}
            {open === "show" ? (
              <>
                {showMe
                  .filter((item) => !item.free_edit)
                  .slice(0, 4)
                  .map((item) => (
                    <button
                      key={item.label}
                      type="button"
                      role="menuitem"
                      disabled={disabled}
                      onClick={() => fill({ text: item.text, intent: "show" })}
                    >
                      {item.label}
                    </button>
                  ))}
                <button
                  type="button"
                  role="menuitem"
                  className="il-composer-own"
                  disabled={disabled}
                  onClick={() => fill({ text: "", intent: "show", ask: true })}
                >
                  I'll ask to see something else
                </button>
              </>
            ) : null}
            {open === "understand" ? (
              <>
                {deeperGoals.map((goal) => {
                  const next = nextOpenDepthLevel(goal) || "deeper";
                  const nextLbl = finishDepthLabel(next) || "Deeper";
                  return (
                    <button
                      key={goal.id}
                      type="button"
                      role="menuitem"
                      disabled={disabled}
                      onClick={() =>
                        fill({
                          text: reachLevelLine(nextLbl, goal.text),
                          intent: "deeper",
                          itemId: goal.id,
                          depth: next,
                        })
                      }
                    >
                      {nextLbl} · {goal.text}
                    </button>
                  );
                })}
                {understand.map((line) => (
                  <button
                    key={line}
                    type="button"
                    role="menuitem"
                    disabled={disabled}
                    onClick={() => fill({ text: line, intent: "again" })}
                  >
                    {line}
                  </button>
                ))}
              </>
            ) : null}
          </div>,
          document.body,
        )
      : null;

  return (
    <div className="il-composer-pills" ref={rootRef}>
      {menu}
      <div className="il-always">
        {canFinish ? (
          <button
            type="button"
            className="il-finish il-chip-btn"
            disabled={disabled}
            onClick={() => onFinish?.()}
          >
            Finish topic
          </button>
        ) : null}
        {visibleNextSteps.length > 0 ? (
          <button
            type="button"
            className={open === "next" ? "is-open" : undefined}
            disabled={disabled}
            aria-expanded={open === "next"}
            aria-haspopup="menu"
            onClick={() => setOpen((current) => (current === "next" ? null : "next"))}
          >
            Progress
            <MenuCaret />
          </button>
        ) : null}
        <button
          type="button"
          className={open === "curious" ? "is-open" : undefined}
          disabled={disabled}
          aria-expanded={open === "curious"}
          aria-haspopup="menu"
          onClick={() => setOpen((current) => (current === "curious" ? null : "curious"))}
        >
          I'm curious
          <MenuCaret />
        </button>
        {quizOpen ? null : (
          <button
            type="button"
            className={open === "show" ? "is-open" : undefined}
            disabled={disabled}
            aria-expanded={open === "show"}
            aria-haspopup="menu"
            onClick={() => setOpen((current) => (current === "show" ? null : "show"))}
          >
            Show me
            <MenuCaret />
          </button>
        )}
        {quizOpen ? null : (
          <button
            type="button"
            className={open === "quiz" ? "is-open" : undefined}
            disabled={disabled || goals.length === 0}
            aria-expanded={open === "quiz"}
            aria-haspopup="menu"
            onClick={() => setOpen((current) => (current === "quiz" ? null : "quiz"))}
          >
            Quiz me
            <MenuCaret />
          </button>
        )}
        <button
          type="button"
          className={open === "help" ? "is-open" : undefined}
          disabled={disabled}
          aria-expanded={open === "help"}
          aria-haspopup="menu"
          onClick={() => setOpen((current) => (current === "help" ? null : "help"))}
        >
          Help
          <MenuCaret />
        </button>
        <button
          type="button"
          className={open === "understand" ? "is-open" : undefined}
          disabled={disabled}
          aria-expanded={open === "understand"}
          aria-haspopup="menu"
          onClick={() => setOpen((current) => (current === "understand" ? null : "understand"))}
        >
          Explain
          <MenuCaret />
        </button>
      </div>
    </div>
  );
}

function MenuCaret() {
  return (
    <span className="il-menu-caret" aria-hidden="true">
      ▾
    </span>
  );
}

function menuLabel(open: MenuId): string {
  if (open === "next") return "Progress";
  if (open === "curious") return "I'm curious";
  if (open === "quiz") return "Quiz me";
  if (open === "understand") return "Explain";
  if (open === "show") return "Show me";
  return "Help";
}
