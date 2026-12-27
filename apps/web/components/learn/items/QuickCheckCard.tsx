"use client";

import { useEffect, useState } from "react";

import { SURENESS_CHOICES } from "@/lib/item-voice";
import { depthSubtitle, finishDepthLabel, outcomeText, type KcItemsPayload } from "@/lib/kc-items";

const LETTERS = ["A", "B", "C", "D"];

export function QuickCheckCard({
  check,
  last,
  goals,
  disabled,
  forcedPick = null,
  onPick,
  onAnswer,
  onDismiss,
}: {
  check: NonNullable<KcItemsPayload["open_check"]>;
  last?: KcItemsPayload["last_check"];
  goals: KcItemsPayload["goals"];
  disabled: boolean;
  forcedPick?: number | null;
  onPick?: (index: number) => void;
  onAnswer: (choiceIndex: number, sureness: string, text: string) => void;
  onDismiss?: () => void;
}) {
  const [picked, setPicked] = useState<number | null>(null);
  const answered = last && last.id === check.id ? last : null;
  const chosen = answered ? answered.picked_index : picked;
  const outcome = outcomeText(goals, check.item_ids);
  const checkDepth = check.depth || answered?.depth || "";
  const depthLabel = finishDepthLabel(checkDepth);
  const depthSub = depthSubtitle(checkDepth);
  useEffect(() => {
    setPicked(null);
  }, [check.id]);
  useEffect(() => {
    if (forcedPick === null || forcedPick === undefined) return;
    setPicked(forcedPick);
  }, [forcedPick]);
  function choose(index: number) {
    setPicked(index);
    onPick?.(index);
  }
  return (
    <section className="il-check" aria-label="Quick check">
      <div className="il-check-head">
        <p className="il-check-for">
          Quick check{outcome ? ` · checks “${outcome}”` : ""}
        </p>
        {depthLabel ? (
          <span className={`il-check-depth is-${checkDepth}`}>
            Can unlock {depthLabel}
            {depthSub ? ` · ${depthSub}` : ""}
          </span>
        ) : null}
      </div>
      <p className="il-check-question">{check.question}</p>
      <div className="il-options">
        {check.options.map((option, index) => {
          const mark =
            answered && chosen === index
              ? answered.counted === "void"
                ? "This one didn't count."
                : answered.correct
                  ? "Your answer · Right"
                  : "Your answer · Wrong"
              : "";
          return (
            <button
              key={option}
              type="button"
              className={chosen === index ? "is-picked" : undefined}
              disabled={disabled || picked !== null || Boolean(answered)}
              aria-pressed={chosen === index}
              onClick={() => choose(index)}
            >
              <span className="il-letter">{LETTERS[index] ?? index + 1}</span>
              <span>{option}</span>
              {mark ? <span className="il-mark">{mark}</span> : null}
            </button>
          );
        })}
      </div>
      {picked !== null && !answered ? (
        <div className="il-sure">
          <p>How sure are you?</p>
          {SURENESS_CHOICES.map((item) => (
            <button
              key={item.id}
              type="button"
              disabled={disabled}
              onClick={() => {
                const choice = check.options[picked];
                if (choice) onAnswer(picked, item.id, choice);
              }}
            >
              {item.label}
            </button>
          ))}
        </div>
      ) : null}
      {!answered && onDismiss ? (
        <button type="button" className="il-skip-check" disabled={disabled} onClick={onDismiss}>
          Skip this check
        </button>
      ) : null}
      {answered ? (
        <>
          {answered.sureness ? (
            <p className="il-sure-kept">
              Asked before marking: how sure are you?{" "}
              {answered.sureness === "pretty_sure" ? "Pretty sure" : answered.sureness === "certain" ? "Certain" : "Guessing"}
            </p>
          ) : null}
          <p className="il-check-result">
            {answered.counted === "void"
              ? "This one didn't count."
              : answered.correct
                ? depthLabel
                  ? `Right · Counts toward ${depthLabel}`
                  : "Right."
                : "Wrong."}
          </p>
        </>
      ) : null}
    </section>
  );
}
