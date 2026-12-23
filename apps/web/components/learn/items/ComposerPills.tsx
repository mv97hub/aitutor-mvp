"use client";

import { useEffect, useRef, useState } from "react";

import {
  canStillGoDeeper,
  curiousQuestions,
  shortOutcome,
  type KcItemGoal,
} from "@/lib/kc-items";

export type ComposerFill = {
  text: string;
  intent: string;
  itemId?: string;
  ask?: boolean;
};

type MenuId = "curious" | "quiz" | "deeper" | "help";

const HELP_LINES = [
  { label: "Say it another way", intent: "again" },
  { label: "Show an example", intent: "example" },
  { label: "I'm stuck", intent: "stuck" },
] as const;

export function ComposerPills({
  disabled,
  bigQuestion,
  goals,
  tutorButtons,
  quizOpen,
  onFill,
}: {
  disabled: boolean;
  bigQuestion: string;
  goals: KcItemGoal[];
  tutorButtons: { intent: string; label: string }[];
  quizOpen: boolean;
  onFill: (fill: ComposerFill) => void;
}) {
  const [open, setOpen] = useState<MenuId | null>(null);
  const rootRef = useRef<HTMLDivElement>(null);
  const questions = curiousQuestions(bigQuestion, goals, tutorButtons);
  const deeperGoals = goals.filter((goal) => canStillGoDeeper(goal));

  useEffect(() => {
    if (!open) return;
    rootRef.current?.closest("form")?.scrollIntoView({ block: "end", inline: "nearest" });
    function onPointer(event: MouseEvent) {
      if (!rootRef.current?.contains(event.target as Node)) setOpen(null);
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

  return (
    <div className="il-composer-pills" ref={rootRef}>
      {open ? (
        <div className="il-composer-menu" role="menu" aria-label={menuLabel(open)}>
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
                disabled={disabled}
                onClick={() => fill({ text: "Tell me a fun fact about this", intent: "wonder" })}
              >
                Tell me a fun fact about this
              </button>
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
          {open === "quiz"
            ? goals.map((goal) => (
                <button
                  key={goal.id}
                  type="button"
                  role="menuitem"
                  disabled={disabled}
                  onClick={() =>
                    fill({
                      text: `Quiz me on ${shortOutcome(goal.text)}`,
                      intent: "check",
                      itemId: goal.id,
                    })
                  }
                >
                  {shortOutcome(goal.text)}
                </button>
              ))
            : null}
          {open === "deeper"
            ? deeperGoals.map((goal) => (
                <button
                  key={goal.id}
                  type="button"
                  role="menuitem"
                  disabled={disabled}
                  onClick={() =>
                    fill({
                      text: `I want to get deeper on ${shortOutcome(goal.text)}`,
                      intent: "deeper",
                      itemId: goal.id,
                    })
                  }
                >
                  {shortOutcome(goal.text)}
                </button>
              ))
            : null}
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
        </div>
      ) : null}
      <div className="il-always">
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
        {deeperGoals.length ? (
          <button
            type="button"
            className={open === "deeper" ? "is-open" : undefined}
            disabled={disabled}
            aria-expanded={open === "deeper"}
            aria-haspopup="menu"
            onClick={() => setOpen((current) => (current === "deeper" ? null : "deeper"))}
          >
            Get deeper
            <MenuCaret />
          </button>
        ) : null}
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
  if (open === "curious") return "I'm curious";
  if (open === "quiz") return "Quiz me";
  if (open === "deeper") return "Get deeper";
  return "Help";
}
