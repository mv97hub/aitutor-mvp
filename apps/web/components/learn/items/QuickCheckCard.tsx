"use client";

import { useEffect, useState } from "react";

import type { KcItemsPayload } from "@/lib/kc-items";

const SURENESS = [
  { id: "guessing", label: "Guessing" },
  { id: "pretty_sure", label: "Pretty sure" },
  { id: "certain", label: "Certain" },
] as const;

export function QuickCheckCard({
  check,
  last,
  disabled,
  onAnswer,
}: {
  check: NonNullable<KcItemsPayload["open_check"]>;
  last?: KcItemsPayload["last_check"];
  disabled: boolean;
  onAnswer: (choiceIndex: number, sureness: string, text: string) => void;
}) {
  const [picked, setPicked] = useState<number | null>(null);
  const answered = last && last.id === check.id ? last : null;
  const chosen = answered ? answered.picked_index : picked;
  useEffect(() => {
    setPicked(null);
  }, [check.id]);
  return (
    <section className="il-check" aria-label="Quick check">
      <p>{check.question}</p>
      <div className="il-options">
        {check.options.map((option, index) => (
          <button
            key={option}
            type="button"
            className={chosen === index ? "is-picked" : undefined}
            disabled={disabled || picked !== null || Boolean(answered)}
            aria-pressed={chosen === index}
            onClick={() => setPicked(index)}
          >
            {option}
          </button>
        ))}
      </div>
      {picked !== null && !answered ? (
        <div className="il-sure">
          <p>How sure are you?</p>
          {SURENESS.map((item) => (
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
      {answered ? (
        <p>{answered.counted === "void" ? "This one didn't count." : answered.correct ? "Right." : "Not quite."}</p>
      ) : null}
    </section>
  );
}
