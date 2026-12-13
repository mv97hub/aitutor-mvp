"use client";

import { useState } from "react";

import { CheckBadgeIcon, IdeaIcon, SparkIcon } from "@/components/learn/art/KinderIcons";
import { SplitPassageReader } from "@/components/learn/blocks/SplitPassageReader";
import { ListenButton } from "@/components/learn/speech/ListenButton";
import { evaluateDraftConceptCoverage, rungBadgeForBlock, sentenceStartersForRung4 } from "@/lib/learn";
import { playTap } from "@/lib/learn-sound";

export type StimulusSpeechContext = {
  ttsAvailable: boolean;
  studentId?: string;
  courseId?: string;
  sessionId?: string;
  voicePreset?: string;
};

export function StageStimulusCard({
  card,
  busy,
  draftText = "",
  onQuickSubmit,
  onInsertStarter,
  speech,
}: {
  card: Record<string, unknown> | null | undefined;
  busy?: boolean;
  draftText?: string;
  onQuickSubmit: (answer: string) => void;
  onInsertStarter?: (starter: string) => void;
  speech?: StimulusSpeechContext;
}) {
  const [deckIdx, setDeckIdx] = useState(0);
  if (!card || typeof card !== "object") return null;

  const blockType = String(card.block_type || "");
  const substep = String(card.substep || "");
  const badge = rungBadgeForBlock(blockType, substep);
  const cleanBadgeLabel = badge.label.replace(/^🧠\s*/, "");

  if (blockType === "passage_ela") {
    const passageSpeak = [String(card.passage_title || ""), String(card.passage_text || "")].filter(Boolean).join(". ");
    return (
      <div className="dfa-stage-card">
        <div className="dfa-stage-card-head">
          <span className={`dfa-rung-badge${badge.hardExercise ? " is-rung-4" : ""}`}>
            {badge.hardExercise ? <IdeaIcon size={15} /> : null}
            <span>{cleanBadgeLabel}</span>
          </span>
          {speech?.ttsAvailable ? (
            <ListenButton
              id={`stimulus-${String(card.block_id || "passage")}`}
              text={passageSpeak}
              ttsAvailable={speech.ttsAvailable}
              studentId={speech.studentId}
              courseId={speech.courseId}
              sessionId={speech.sessionId}
              surface="lesson"
              presetId={speech.voicePreset}
              cacheScope="shared_static"
              compact
              label="Read passage"
            />
          ) : null}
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
    const explainSpeak = [active?.title, active?.explanation, active?.analogy].filter(Boolean).join(". ");
    return (
      <article className="dfa-stage-card" aria-label="Interactive concept deck">
        <div className="dfa-stage-card-head">
          <span className="dfa-rung-badge">{cleanBadgeLabel}</span>
          <span className="dfa-stage-card-head-right">
            {speech?.ttsAvailable ? (
              <ListenButton
                id={`stimulus-${String(card.block_id || "explain")}-${safeIdx}`}
                text={explainSpeak}
                ttsAvailable={speech.ttsAvailable}
                studentId={speech.studentId}
                courseId={speech.courseId}
                sessionId={speech.sessionId}
                surface="lesson"
                presetId={speech.voicePreset}
                cacheScope="shared_static"
                compact
              />
            ) : null}
            <small className="learn-quiet">
              Card {safeIdx + 1} of {topics.length}
            </small>
          </span>
        </div>
        {active?.title ? <h3>{active.title}</h3> : null}
        {active?.explanation ? <p>{active.explanation}</p> : null}
        {active?.analogy ? (
          <p className="dfa-analogy-note dfa-inline-eyebrow">
            <SparkIcon size={15} />
            <span>{active.analogy}</span>
          </p>
        ) : null}
        {topics.length > 1 ? (
          <div className="learn-actions">
            <button
              type="button"
              className="learn-btn ghost"
              disabled={safeIdx === 0}
              onClick={() => {
                playTap();
                setDeckIdx((i) => Math.max(0, i - 1));
              }}
            >
              ← Prev card
            </button>
            <button
              type="button"
              className="learn-btn"
              disabled={safeIdx >= topics.length - 1}
              onClick={() => {
                playTap();
                setDeckIdx((i) => Math.min(topics.length - 1, i + 1));
              }}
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
    const caseSpeak = [
      caseA ? `Case A: ${caseA}` : "",
      caseB ? `Case B: ${caseB}` : "",
      card.transfer_prompt ? `New scenario: ${String(card.transfer_prompt)}` : "",
    ]
      .filter(Boolean)
      .join(". ");
    return (
      <article className="dfa-stage-card" aria-label="Case comparison">
        <div className="dfa-stage-card-head">
          <span className={`dfa-rung-badge${badge.hardExercise ? " is-rung-4" : ""}`}>
            {badge.hardExercise ? <IdeaIcon size={15} /> : null}
            <span>{cleanBadgeLabel}</span>
          </span>
          {speech?.ttsAvailable ? (
            <ListenButton
              id={`stimulus-${String(card.block_id || "case")}`}
              text={caseSpeak}
              ttsAvailable={speech.ttsAvailable}
              studentId={speech.studentId}
              courseId={speech.courseId}
              sessionId={speech.sessionId}
              surface="lesson"
              presetId={speech.voicePreset}
              cacheScope="shared_static"
              compact
            />
          ) : null}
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
    const workedSpeak = [
      card.problem_statement ? `Problem: ${String(card.problem_statement)}` : "",
      ...(substep !== "solo_solve"
        ? steps.map((st) =>
            st.is_faded ? `Step ${st.step_number}: your turn to fill in.` : `Step ${st.step_number}: ${st.text}`,
          )
        : []),
      substep === "solo_solve" && card.solo_problem ? `Solo challenge: ${String(card.solo_problem)}` : "",
    ]
      .filter(Boolean)
      .join(" ");
    return (
      <article className="dfa-stage-card" aria-label="Worked example workbench">
        <div className="dfa-stage-card-head">
          <span className="dfa-rung-badge">{cleanBadgeLabel}</span>
          <span className="dfa-stage-card-head-right">
            {speech?.ttsAvailable ? (
              <ListenButton
                id={`stimulus-${String(card.block_id || "worked")}-${substep}`}
                text={workedSpeak}
                ttsAvailable={speech.ttsAvailable}
                studentId={speech.studentId}
                courseId={speech.courseId}
                sessionId={speech.sessionId}
                surface="lesson"
                presetId={speech.voicePreset}
                cacheScope="shared_static"
                compact
              />
            ) : null}
            <strong>{substep === "solo_solve" ? "Solo Turn" : "Complete the Missing Step"}</strong>
          </span>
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
    const coverage = evaluateDraftConceptCoverage(concepts, draftText);
    const coveredCount = coverage.filter((c) => c.covered).length;
    const starters = sentenceStartersForRung4(blockType);
    const promptText =
      blockType === "teach_back"
        ? String(card.peer_follow_up_question || card.peer_persona_prompt || "")
        : String(card.central_dilemma || card.initial_probe || "");
    if (!promptText && concepts.length === 0) return null;
    return (
      <article className="dfa-stage-card dfa-rung4-card" aria-label="Deep thinking synthesis">
        <div className="dfa-stage-card-head">
          <span className="dfa-rung-badge is-rung-4">
            <IdeaIcon size={15} />
            <span>{cleanBadgeLabel}</span>
          </span>
          <span className="dfa-stage-card-head-right">
            {speech?.ttsAvailable && promptText ? (
              <ListenButton
                id={`stimulus-${String(card.block_id || "rung4")}`}
                text={promptText}
                ttsAvailable={speech.ttsAvailable}
                studentId={speech.studentId}
                courseId={speech.courseId}
                sessionId={speech.sessionId}
                surface="lesson"
                presetId={speech.voicePreset}
                cacheScope="shared_static"
                compact
              />
            ) : null}
            {concepts.length > 0 ? (
              <small className="learn-quiet">
                {coveredCount}/{concepts.length} key ideas woven in
              </small>
            ) : null}
          </span>
        </div>
        {promptText ? <p className="dfa-rung4-prompt">{promptText}</p> : null}
        {coverage.length > 0 ? (
          <div>
            <small className="learn-quiet">Ideas to weave into your own words:</small>
            <div className="dfa-concept-pills">
              {coverage.map((item, idx) => (
                <span key={idx} className={`dfa-concept-pill${item.covered ? " is-covered" : ""}`}>
                  {item.covered ? <CheckBadgeIcon size={14} /> : <SparkIcon size={14} />}
                  <span>{item.concept}</span>
                </span>
              ))}
            </div>
          </div>
        ) : null}
        {onInsertStarter && starters.length > 0 ? (
          <div className="dfa-starter-row">
            <small className="learn-quiet">Optional sentence starters:</small>
            <div className="dfa-starter-chips">
              {starters.map((chip) => (
                <button
                  key={chip}
                  type="button"
                  className="dfa-starter-chip"
                  disabled={busy}
                  onClick={() => {
                    playTap();
                    onInsertStarter(chip);
                  }}
                >
                  + &ldquo;{chip.trim()}…&rdquo;
                </button>
              ))}
            </div>
          </div>
        ) : null}
      </article>
    );
  }

  return null;
}
