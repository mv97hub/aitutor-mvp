"use client";

import { useState } from "react";

import { SplitPassageReader } from "@/components/learn/blocks/SplitPassageReader";
import { rungBadgeForBlock } from "@/lib/learn";

export function StageStimulusCard({
  card,
  busy,
  onQuickSubmit,
}: {
  card: Record<string, unknown> | null | undefined;
  busy?: boolean;
  onQuickSubmit: (answer: string) => void;
}) {
  const [deckIdx, setDeckIdx] = useState(0);
  if (!card || typeof card !== "object") return null;

  const blockType = String(card.block_type || "");
  const substep = String(card.substep || "");
  const badge = rungBadgeForBlock(blockType, substep);

  if (blockType === "passage_ela") {
    return (
      <div className="dfa-stage-card">
        <div className="dfa-stage-card-head">
          <span className={`dfa-rung-badge${badge.hardExercise ? " is-rung-4" : ""}`}>{badge.label}</span>
        </div>
        <SplitPassageReader
          title={String(card.passage_title || "")}
          genre={String(card.passage_genre || "")}
          passageText={String(card.passage_text || "")}
          substep={substep}
          evidencePrompt={String(card.evidence_prompt || "")}
          busy={busy}
          onCiteSentence={onQuickSubmit}
        />
      </div>
    );
  }

  if (blockType === "explanation") {
    const topics = Array.isArray(card.topics) ? (card.topics as { title?: string; explanation?: string; analogy?: string }[]) : [];
    if (topics.length === 0) return null;
    const safeIdx = Math.min(deckIdx, topics.length - 1);
    const active = topics[safeIdx];
    return (
      <article className="dfa-stage-card" aria-label="Interactive concept deck">
        <div className="dfa-stage-card-head">
          <span className="dfa-rung-badge">{badge.label}</span>
          <small>
            Card {safeIdx + 1} of {topics.length}
          </small>
        </div>
        {active?.title ? <h3>{active.title}</h3> : null}
        {active?.explanation ? <p>{active.explanation}</p> : null}
        {active?.analogy ? <p className="dfa-analogy-note">✨ {active.analogy}</p> : null}
        {topics.length > 1 ? (
          <div className="learn-actions">
            <button
              type="button"
              className="learn-btn ghost"
              disabled={safeIdx === 0}
              onClick={() => setDeckIdx((i) => Math.max(0, i - 1))}
            >
              ← Prev card
            </button>
            <button
              type="button"
              className="learn-btn"
              disabled={safeIdx >= topics.length - 1}
              onClick={() => setDeckIdx((i) => Math.min(topics.length - 1, i + 1))}
            >
              Next card →
            </button>
          </div>
        ) : null}
      </article>
    );
  }

  if (blockType === "case_study") {
    const caseA = String(card.case_a || "");
    const caseB = String(card.case_b || "");
    if (!caseA && !caseB) return null;
    return (
      <article className="dfa-stage-card" aria-label="Case comparison">
        <div className="dfa-stage-card-head">
          <span className={`dfa-rung-badge${badge.hardExercise ? " is-rung-4" : ""}`}>{badge.label}</span>
        </div>
        <div className="dfa-case-split-grid">
          <div className="dfa-case-box">
            <strong>Case A</strong>
            <p>{caseA}</p>
          </div>
          <div className="dfa-case-box">
            <strong>Case B</strong>
            <p>{caseB}</p>
          </div>
        </div>
        {card.transfer_prompt ? (
          <p className="learn-quiet">
            <strong>New Scenario:</strong> {String(card.transfer_prompt)}
          </p>
        ) : null}
      </article>
    );
  }

  if (blockType === "worked_example") {
    const steps = Array.isArray(card.steps)
      ? (card.steps as { step_number: number; text: string; is_faded: boolean }[])
      : [];
    return (
      <article className="dfa-stage-card" aria-label="Worked example workbench">
        <div className="dfa-stage-card-head">
          <span className="dfa-rung-badge">{badge.label}</span>
          <strong>{substep === "solo_solve" ? "Solo Turn" : "Complete the Missing Step"}</strong>
        </div>
        {card.problem_statement ? <p><strong>Problem:</strong> {String(card.problem_statement)}</p> : null}
        {steps.length > 0 && substep !== "solo_solve" ? (
          <ol className="dfa-worked-steps">
            {steps.map((st) => (
              <li key={st.step_number} className={st.is_faded ? "is-faded-slot" : ""}>
                {st.is_faded ? <strong>[Your turn — fill in Step {st.step_number} below!]</strong> : st.text}
              </li>
            ))}
          </ol>
        ) : null}
        {substep === "solo_solve" && card.solo_problem ? (
          <p><strong>Solo Challenge:</strong> {String(card.solo_problem)}</p>
        ) : null}
      </article>
    );
  }

  if (blockType === "teach_back" || blockType === "socratic") {
    const concepts = Array.isArray(card.required_concepts) ? (card.required_concepts as string[]) : [];
    const promptText =
      blockType === "teach_back"
        ? String(card.peer_follow_up_question || card.peer_persona_prompt || "")
        : String(card.central_dilemma || card.initial_probe || "");
    if (!promptText && concepts.length === 0) return null;
    return (
      <article className="dfa-stage-card" aria-label="Deep thinking synthesis">
        <div className="dfa-stage-card-head">
          <span className="dfa-rung-badge is-rung-4">{badge.label}</span>
        </div>
        {promptText ? <p>{promptText}</p> : null}
        {concepts.length > 0 ? (
          <div>
            <small className="learn-quiet">Ideas to weave into your own words:</small>
            <div className="dfa-concept-pills">
              {concepts.map((c, idx) => (
                <span key={idx} className="dfa-concept-pill">
                  ✦ {c}
                </span>
              ))}
            </div>
          </div>
        ) : null}
      </article>
    );
  }

  return null;
}
