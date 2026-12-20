"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";

import { api } from "@/lib/api";
import type { KcComponent, KcCourse } from "@/lib/kc";
import {
  DEPTH_WORDS,
  depthLevel,
  emptyGoal,
  moveItem,
  nextGoalId,
  specForSave,
  specFromComponent,
  type KcLearningGoal,
  type KcLearningSpec,
} from "@/lib/kc-goals";

export function KcGoalsEditor({ course, component }: { course: KcCourse; component: KcComponent }) {
  const router = useRouter();
  const [spec, setSpec] = useState<KcLearningSpec>(() => specFromComponent(component.learning_spec));
  const [problems, setProblems] = useState<string[]>([]);
  const [courseProblems, setCourseProblems] = useState<string[]>([]);
  const [courseReady, setCourseReady] = useState(Boolean(course.ready));
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  function updateGoal(index: number, patch: Partial<KcLearningGoal>) {
    setSpec((current) => ({
      ...current,
      outcomes: current.outcomes.map((item, itemIndex) => (itemIndex === index ? { ...item, ...patch } : item)),
    }));
  }

  async function saveSpec() {
    setBusy(true);
    setError(null);
    try {
      const saved = await api<{ learning_spec: Record<string, unknown>; problems: string[] }>(
        `/kc/nodes/${component.id}/learning-spec`,
        {
          method: "PUT",
          body: JSON.stringify({ learning_spec: specForSave(spec) }),
        },
      );
      setSpec(specFromComponent(saved.learning_spec));
      setProblems(saved.problems);
    } catch (err) {
      setError(err instanceof Error ? err.message : "The outcomes did not save.");
    } finally {
      setBusy(false);
    }
  }

  async function checkDone() {
    setBusy(true);
    setError(null);
    try {
      await api(`/kc/courses/${course.id}/ready`, { method: "POST" });
      setCourseProblems([]);
      setCourseReady(true);
      router.refresh();
    } catch (err) {
      const message = err instanceof Error ? err.message : "The course is not ready.";
      setCourseProblems(message.split(" · ").filter(Boolean));
      setCourseReady(false);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="kc-goals-editor" aria-label={`${component.title} outcomes`}>
      <h2>{component.title}</h2>
      {error ? (
        <div className="banner" role="alert">
          <p>{error}</p>
        </div>
      ) : null}
      <label>
        Big question
        <input value={spec.big_question} onChange={(event) => setSpec({ ...spec, big_question: event.target.value })} />
      </label>
      <label>
        Hooks, optional, one per line
        <textarea
          rows={2}
          value={spec.hooks.join("\n")}
          onChange={(event) => setSpec({ ...spec, hooks: event.target.value.split("\n") })}
        />
      </label>
      <h3>Outcomes</h3>
      <p className="ds-quiet">One sentence in the child&apos;s words. This is the key success for the component.</p>
      {spec.outcomes.map((goal, index) => (
        <article key={goal.id} className="kc-outcome-card">
          <label>
            Outcome {goal.id}
            <textarea
              rows={2}
              value={goal.text}
              onChange={(event) => updateGoal(index, { text: event.target.value })}
            />
          </label>
          <div className="kc-outcome-fields">
            <label>
              Priority
              <select
                value={goal.priority}
                onChange={(event) => updateGoal(index, { priority: event.target.value as "core" | "stretch" })}
              >
                <option value="core">Must-have</option>
                <option value="stretch">Extra</option>
              </select>
            </label>
            <label>
              Depth
              <select
                value={goal.target_level}
                onChange={(event) => updateGoal(index, { target_level: depthLevel(Number(event.target.value)) })}
              >
                {DEPTH_WORDS.map((item) => (
                  <option key={item.level} value={item.level}>
                    {item.label}
                  </option>
                ))}
              </select>
            </label>
          </div>
          <label>
            Grading line
            <textarea
              rows={2}
              value={goal.success?.line || ""}
              onChange={(event) => updateGoal(index, { success: { ...goal.success, line: event.target.value } })}
            />
          </label>
          <label>
            Checks, one per line
            <textarea
              rows={2}
              value={(goal.success?.checks || []).join("\n")}
              onChange={(event) =>
                updateGoal(index, { success: { ...goal.success, checks: event.target.value.split("\n") } })
              }
            />
          </label>
          <label>
            Mistakes, optional, one per line
            <textarea
              rows={2}
              value={(goal.misconceptions || []).map((item) => item.text).join("\n")}
              onChange={(event) =>
                updateGoal(index, {
                  misconceptions: event.target.value
                    .split("\n")
                    .filter(Boolean)
                    .map((text, misconceptionIndex) => ({ id: `m${misconceptionIndex + 1}`, text })),
                })
              }
            />
          </label>
          <div className="kc-pipeline-actions">
            <button
              type="button"
              className="ghost"
              onClick={() => setSpec({ ...spec, outcomes: moveItem(spec.outcomes, index, -1) })}
            >
              Up
            </button>
            <button
              type="button"
              className="ghost"
              onClick={() => setSpec({ ...spec, outcomes: moveItem(spec.outcomes, index, 1) })}
            >
              Down
            </button>
            <button
              type="button"
              className="ghost"
              onClick={() => setSpec({ ...spec, outcomes: spec.outcomes.filter((_, itemIndex) => itemIndex !== index) })}
            >
              Remove
            </button>
          </div>
        </article>
      ))}
      <button
        type="button"
        className="button"
        onClick={() => setSpec({ ...spec, outcomes: [...spec.outcomes, emptyGoal(nextGoalId(spec.outcomes))] })}
      >
        Add an outcome
      </button>
      <label>
        Key items, one per line
        <textarea
          rows={5}
          value={spec.key_items.join("\n")}
          onChange={(event) => setSpec({ ...spec, key_items: event.target.value.split("\n") })}
        />
      </label>
      <button type="button" className="button" disabled={busy} onClick={() => void saveSpec()}>
        Save outcomes
      </button>
      {problems.length ? (
        <ul aria-label="Lesson problems">
          {problems.map((problem) => (
            <li key={problem}>{problem}</li>
          ))}
        </ul>
      ) : null}
      <section aria-label="Definition of done">
        <h3>Definition of done</h3>
        <button type="button" className="button" disabled={busy} onClick={() => void checkDone()}>
          Check definition of done
        </button>
        {courseProblems.length ? (
          <ul>
            {courseProblems.map((problem) => (
              <li key={problem}>{problem}</li>
            ))}
          </ul>
        ) : courseReady ? (
          <p>This course is ready.</p>
        ) : (
          <p className="ds-quiet">Check the definition of done to see whether this course can be marked ready.</p>
        )}
      </section>
    </section>
  );
}
