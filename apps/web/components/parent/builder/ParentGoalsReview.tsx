"use client";

import { useEffect, useState } from "react";

import { api } from "@/lib/api";
import {
  FINISH_DEPTH_WORDS,
  emptyGoal,
  emptyKeyItem,
  finishDepth,
  moveItem,
  nextGoalId,
  specForSave,
  specFromComponent,
  type KcFinishDepth,
  type KcKeyItem,
  type KcLearningGoal,
  type KcLearningSpec,
} from "@/lib/kc-goals";

function DepthLines({
  basic,
  deeper,
  expert,
  disabled,
  onChange,
}: {
  basic: string;
  deeper: string;
  expert: string;
  disabled: boolean;
  onChange: (patch: { basic?: string; deeper?: string; expert?: string }) => void;
}) {
  return (
    <div className="kc-depth-lines">
      <label>
        Basic (Big Picture)
        <textarea rows={2} value={basic} disabled={disabled} onChange={(event) => onChange({ basic: event.target.value })} />
      </label>
      <label>
        Deeper (Why &amp; Use)
        <textarea rows={2} value={deeper} disabled={disabled} onChange={(event) => onChange({ deeper: event.target.value })} />
      </label>
      <label>
        Expert (Limits &amp; Teach)
        <textarea rows={2} value={expert} disabled={disabled} onChange={(event) => onChange({ expert: event.target.value })} />
      </label>
    </div>
  );
}

export function ParentGoalsReview({
  parentId,
  courseId,
  lessonId,
  audience,
  rawSpec,
  editable,
  onSaved,
  maps = [],
}: {
  parentId: string;
  courseId: string;
  lessonId: string;
  audience: string;
  rawSpec: unknown;
  editable: boolean;
  onSaved: (spec: Record<string, unknown>) => void;
  maps?: { id: string; title: string }[];
}) {
  const [spec, setSpec] = useState<KcLearningSpec>(() => specFromComponent(rawSpec, audience));
  const [problems, setProblems] = useState<string[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");

  useEffect(() => {
    setSpec(specFromComponent(rawSpec, audience));
    setProblems([]);
    setError("");
    setNote("");
    // Reload the editor when the parent opens a different lesson.
    // A save updates rawSpec on the same lesson and must keep the saved note.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [lessonId]);

  function updateGoal(index: number, patch: Partial<KcLearningGoal>) {
    setSpec((current) => ({
      ...current,
      outcomes: current.outcomes.map((item, itemIndex) => (itemIndex === index ? { ...item, ...patch } : item)),
    }));
  }

  function updateKeyItem(index: number, patch: Partial<KcKeyItem>) {
    setSpec((current) => ({
      ...current,
      key_items: current.key_items.map((item, itemIndex) => (itemIndex === index ? { ...item, ...patch } : item)),
    }));
  }

  async function save() {
    setBusy(true);
    setError("");
    setNote("");
    try {
      const saved = await api<{ learning_spec: Record<string, unknown>; problems: string[] }>(
        `/parents/${parentId}/courses/${courseId}/lessons/${lessonId}/goals`,
        {
          method: "PUT",
          body: JSON.stringify({ learning_spec: specForSave(spec) }),
        },
      );
      setSpec(specFromComponent(saved.learning_spec, audience));
      setProblems(saved.problems ?? []);
      onSaved(saved.learning_spec);
      setNote(saved.problems?.length ? "Saved. This lesson still needs a few lines before it can be published." : "Saved.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "The outcomes did not save.");
    } finally {
      setBusy(false);
    }
  }

  const mustHave = spec.outcomes.filter((item) => item.priority === "core");
  const extras = spec.outcomes.filter((item) => item.priority === "stretch");
  const finishLabel = FINISH_DEPTH_WORDS.find((item) => item.value === spec.finish_depth)?.label ?? "Basic";

  return (
    <div className="parent-review-goals">
      <p className="learn-quiet">
        Each outcome is one sentence in your child&apos;s words. Basic, Deeper, and Expert say how far into the topic they
        went. The child can finish at {finishLabel}, or keep digging.
      </p>
      <label>
        <span className="parent-review-caption">Big question</span>
        <input
          aria-label="Big question"
          value={spec.big_question}
          disabled={!editable || busy}
          onChange={(event) => setSpec({ ...spec, big_question: event.target.value })}
        />
      </label>
      {maps.length ? (
        <fieldset>
          <legend>Stored maps for this lesson</legend>
          {maps.map((item) => {
            const checked = (spec.map_ids ?? []).includes(item.id);
            return (
              <label key={item.id}>
                <input
                  type="checkbox"
                  checked={checked}
                  disabled={!editable || busy}
                  onChange={() =>
                    setSpec({
                      ...spec,
                      map_ids: checked ? (spec.map_ids ?? []).filter((mapId) => mapId !== item.id) : [...(spec.map_ids ?? []), item.id],
                    })
                  }
                />
                {item.title || item.id}
              </label>
            );
          })}
        </fieldset>
      ) : null}
      <label>
        <span className="parent-review-caption">Finish depth</span>
        <select
          aria-label="Finish depth"
          value={spec.finish_depth}
          disabled={!editable || busy}
          onChange={(event) => setSpec({ ...spec, finish_depth: finishDepth(event.target.value) as KcFinishDepth })}
        >
          {FINISH_DEPTH_WORDS.map((item) => (
            <option key={item.value} value={item.value}>
              {item.label}
            </option>
          ))}
        </select>
      </label>
      <h3>Outcomes</h3>
      {spec.outcomes.map((goal, index) => (
        <article key={goal.id} className="kc-outcome-card">
          <label>
            <span className="parent-review-caption">Outcome {index + 1}</span>
            <textarea
              aria-label={`Outcome ${index + 1}`}
              rows={2}
              value={goal.text}
              disabled={!editable || busy}
              onChange={(event) => updateGoal(index, { text: event.target.value })}
            />
          </label>
          <label>
            <span className="parent-review-caption">Must-have or extra</span>
            <select
              aria-label={`Outcome ${index + 1} priority`}
              value={goal.priority}
              disabled={!editable || busy}
              onChange={(event) => updateGoal(index, { priority: event.target.value as "core" | "stretch" })}
            >
              <option value="core">Must-have</option>
              <option value="stretch">Extra</option>
            </select>
          </label>
          <label>
            <span className="parent-review-caption">What a good answer shows</span>
            <textarea
              rows={2}
              value={goal.success?.line || ""}
              disabled={!editable || busy}
              onChange={(event) => updateGoal(index, { success: { ...goal.success, line: event.target.value } })}
            />
          </label>
          <DepthLines
            basic={goal.basic}
            deeper={goal.deeper}
            expert={goal.expert}
            disabled={!editable || busy}
            onChange={(patch) => updateGoal(index, patch)}
          />
          <div className="parent-review-activity-head">
            <button
              className="learn-btn"
              type="button"
              disabled={!editable || busy || index === 0}
              onClick={() => setSpec({ ...spec, outcomes: moveItem(spec.outcomes, index, -1) })}
            >
              Up
            </button>
            <button
              className="learn-btn"
              type="button"
              disabled={!editable || busy || index === spec.outcomes.length - 1}
              onClick={() => setSpec({ ...spec, outcomes: moveItem(spec.outcomes, index, 1) })}
            >
              Down
            </button>
            <button
              className="learn-btn"
              type="button"
              disabled={!editable || busy}
              onClick={() => setSpec({ ...spec, outcomes: spec.outcomes.filter((_, itemIndex) => itemIndex !== index) })}
            >
              Remove
            </button>
          </div>
        </article>
      ))}
      <button
        className="learn-btn"
        type="button"
        disabled={!editable || busy || spec.outcomes.length >= 7}
        onClick={() => setSpec({ ...spec, outcomes: [...spec.outcomes, emptyGoal(nextGoalId(spec.outcomes))] })}
      >
        Add an outcome
      </button>
      <h3>Key items</h3>
      <p className="learn-quiet">Short teaching points. Each one has Basic, Deeper, and Expert lines. They are not a second list for the child.</p>
      {spec.key_items.map((item, index) => (
        <article key={`key-${index}`} className="kc-outcome-card">
          <label>
            <span className="parent-review-caption">Key item {index + 1}</span>
            <input
              aria-label={`Key item ${index + 1}`}
              value={item.text}
              disabled={!editable || busy}
              onChange={(event) => updateKeyItem(index, { text: event.target.value })}
            />
          </label>
          <DepthLines
            basic={item.basic}
            deeper={item.deeper}
            expert={item.expert}
            disabled={!editable || busy}
            onChange={(patch) => updateKeyItem(index, patch)}
          />
          <button
            className="learn-btn"
            type="button"
            disabled={!editable || busy}
            onClick={() => setSpec({ ...spec, key_items: spec.key_items.filter((_, itemIndex) => itemIndex !== index) })}
          >
            Remove
          </button>
        </article>
      ))}
      <button
        className="learn-btn"
        type="button"
        disabled={!editable || busy || spec.key_items.length >= 7}
        onClick={() => setSpec({ ...spec, key_items: [...spec.key_items, emptyKeyItem()] })}
      >
        Add a key item
      </button>
      <div className="parent-describe-actions">
        <button className="learn-btn primary" type="button" disabled={!editable || busy} onClick={() => void save()}>
          Save outcomes
        </button>
      </div>
      {note ? <p className="learn-quiet">{note}</p> : null}
      {error ? (
        <div className="banner" role="alert">
          <p>{error}</p>
        </div>
      ) : null}
      {problems.length ? (
        <ul aria-label="Lesson problems">
          {problems.map((problem) => (
            <li key={problem}>{problem}</li>
          ))}
        </ul>
      ) : null}
      <section className="parent-review-preview" aria-label="As a child sees it">
        <h3>As a child sees it</h3>
        <p className="learn-quiet">Key success, in the child&apos;s words. This does not start the lesson.</p>
        <p>{spec.big_question || "This lesson has no big question yet."}</p>
        <p className="learn-quiet">Finish at {finishLabel}</p>
        <ol>
          {mustHave.map((item) => (
            <li key={item.id}>{item.text || "Outcome"}</li>
          ))}
        </ol>
        {extras.length ? (
          <>
            <p className="learn-quiet">Optional</p>
            <ul>
              {extras.map((item) => (
                <li key={item.id}>{item.text || "Outcome"}</li>
              ))}
            </ul>
          </>
        ) : null}
        {mustHave.length === 0 ? <p>This lesson has no outcomes yet.</p> : null}
      </section>
    </div>
  );
}
