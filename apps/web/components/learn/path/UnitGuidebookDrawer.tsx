"use client";

import { useEffect } from "react";

import {
  CompassIcon,
  GuidebookIcon,
  IdeaIcon,
  SparkIcon,
  TargetIcon,
  WarningIcon,
} from "@/components/learn/art/KinderIcons";
import type { KcPathUnit } from "@/lib/kc";

export function UnitGuidebookDrawer({
  unit,
  onClose,
}: {
  unit: KcPathUnit;
  onClose: () => void;
}) {
  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape") onClose();
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const { guidebook } = unit;

  return (
    <div className="prompt-backdrop" role="presentation" onMouseDown={onClose}>
      <aside
        className={`prompt-dialog learn-dialog dfa-guidebook-drawer palette-${unit.theme_palette}`}
        role="dialog"
        aria-modal="true"
        aria-labelledby="dfa-guidebook-title"
        onMouseDown={(event) => event.stopPropagation()}
      >
        <header className="dfa-guidebook-header">
          <div>
            <p className="eyebrow dfa-inline-eyebrow">
              <GuidebookIcon size={16} />
              <span>Unit {unit.unit_index + 1} Guidebook</span>
            </p>
            <h2 id="dfa-guidebook-title">{unit.title}</h2>
            {unit.description ? <p>{unit.description}</p> : null}
          </div>
          <button type="button" className="learn-btn ghost" onClick={onClose}>
            Close
          </button>
        </header>

        <div className="prompt-body dfa-guidebook-body">
          {unit.can_do_statements.length > 0 ? (
            <section className="dfa-guidebook-section">
              <h3 className="dfa-inline-heading">
                <TargetIcon size={18} />
                <span>What You&apos;ll Be Able To Do</span>
              </h3>
              <ul className="dfa-cando-list">
                {unit.can_do_statements.map((stmt, idx) => (
                  <li key={idx}>{stmt}</li>
                ))}
              </ul>
            </section>
          ) : null}

          {guidebook.core_ideas.length > 0 ? (
            <section className="dfa-guidebook-section">
              <h3 className="dfa-inline-heading">
                <IdeaIcon size={18} />
                <span>Key Concepts</span>
              </h3>
              <div className="dfa-guidebook-cards">
                {guidebook.core_ideas.map((idea) => (
                  <article key={idea.kc_id} className="dfa-guidebook-card">
                    <strong>{idea.title}</strong>
                    <p>{idea.summary}</p>
                  </article>
                ))}
              </div>
            </section>
          ) : null}

          {guidebook.explanation_cards.length > 0 ? (
            <section className="dfa-guidebook-section">
              <h3 className="dfa-inline-heading">
                <SparkIcon size={18} />
                <span>Closer Look &amp; Analogies</span>
              </h3>
              <div className="dfa-guidebook-cards">
                {guidebook.explanation_cards.map((card, idx) => (
                  <article key={`${card.title}-${idx}`} className="dfa-guidebook-card">
                    <span className="eyebrow">{card.stage_title}</span>
                    <strong>{card.title}</strong>
                    <p>{card.explanation}</p>
                    {card.analogy ? <p className="dfa-analogy-note">Think of it like: {card.analogy}</p> : null}
                  </article>
                ))}
              </div>
            </section>
          ) : null}

          {guidebook.worked_examples.length > 0 ? (
            <section className="dfa-guidebook-section">
              <h3 className="dfa-inline-heading">
                <CompassIcon size={18} />
                <span>Worked Step Preview</span>
              </h3>
              {guidebook.worked_examples.map((we, idx) => (
                <article key={idx} className="dfa-guidebook-card">
                  <strong>{we.problem_statement}</strong>
                  <ol className="dfa-worked-steps">
                    {we.steps.map((step, sIdx) => (
                      <li key={sIdx}>{step}</li>
                    ))}
                  </ol>
                </article>
              ))}
            </section>
          ) : null}

          {guidebook.watch_out_for.length > 0 ? (
            <section className="dfa-guidebook-section">
              <h3 className="dfa-inline-heading">
                <WarningIcon size={18} />
                <span>Common Traps to Watch Out For</span>
              </h3>
              <ul className="dfa-pitfall-list">
                {guidebook.watch_out_for.map((trap, idx) => (
                  <li key={idx}>{trap}</li>
                ))}
              </ul>
            </section>
          ) : null}
        </div>
      </aside>
    </div>
  );
}
