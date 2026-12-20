"use client";

import { useMemo, useState } from "react";
import { useRouter } from "next/navigation";

import { api } from "@/lib/api";
import type { KcComponent, KcCourse } from "@/lib/kc";
import {
  canAddOutcome,
  canRemoveOutcome,
  emptyGoal,
  emptySpec,
  moveItem,
  nextGoalId,
  type KcLearningGoal,
  type KcLearningSpec,
  type KcOutcome,
} from "@/lib/kc-goals";

const KINDS = ["fact", "concept", "procedure", "cause", "judgement"] as const;
const SKILLS = ["evidence", "perspectives", "causes", "inquiry", "errors", "transfer", "explaining", "calibration"];

function specOf(component: KcComponent): KcLearningSpec {
  const raw = component.learning_spec;
  if (!raw || typeof raw !== "object" || !("items" in raw)) return emptySpec();
  const base = emptySpec();
  const items = Array.isArray(raw.items) ? (raw.items as KcLearningGoal[]) : [];
  const check = raw.fixed_check && typeof raw.fixed_check === "object" ? (raw.fixed_check as KcLearningSpec["fixed_check"]) : base.fixed_check;
  return {
    version: 1,
    big_question: String(raw.big_question || ""),
    hooks: Array.isArray(raw.hooks) && raw.hooks.length ? raw.hooks.map(String) : [""],
    items,
    material: Array.isArray(raw.material) ? raw.material : [],
    fixed_check: {
      question: String(check.question || ""),
      options: Array.isArray(check.options) && check.options.length ? check.options.map(String) : ["", "", ""],
      answer_index: Number(check.answer_index) || 0,
      item_id: String(check.item_id || ""),
    },
  };
}

export function KcGoalsEditor({ course, component }: { course: KcCourse; component: KcComponent }) {
  const router = useRouter();
  const [spec, setSpec] = useState<KcLearningSpec>(() => specOf(component));
  const [outcomes, setOutcomes] = useState<KcOutcome[]>(course.outcomes ?? []);
  const [problems, setProblems] = useState<string[]>([]);
  const [courseProblems, setCourseProblems] = useState<string[]>([]);
  const [courseReady, setCourseReady] = useState(Boolean(course.ready));
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const coreGoals = useMemo(() => spec.items.filter((item) => item.priority === "core"), [spec.items]);

  function updateGoal(index: number, patch: Partial<KcLearningGoal>) {
    setSpec((current) => ({
      ...current,
      items: current.items.map((item, itemIndex) => (itemIndex === index ? { ...item, ...patch } : item)),
    }));
  }

  async function saveSpec() {
    setBusy(true);
    setError(null);
    try {
      const saved = await api<{ learning_spec: KcLearningSpec; problems: string[] }>(`/kc/nodes/${component.id}/learning-spec`, {
        method: "PUT",
        body: JSON.stringify({ learning_spec: spec }),
      });
      setSpec(specOf({ ...component, learning_spec: saved.learning_spec }));
      setProblems(saved.problems);
    } catch (err) {
      setError(err instanceof Error ? err.message : "The goals did not save.");
    } finally {
      setBusy(false);
    }
  }

  async function saveOutcomes() {
    setBusy(true);
    setError(null);
    try {
      const saved = await api<KcCourse>(`/kc/courses/${course.id}/outcomes`, {
        method: "PUT",
        body: JSON.stringify({ outcomes }),
      });
      setOutcomes(saved.outcomes ?? []);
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
    <section className="kc-goals-editor" aria-label={`${component.title} learning goals`}>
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
        Hooks, one per line
        <textarea
          rows={3}
          value={spec.hooks.join("\n")}
          onChange={(event) => setSpec({ ...spec, hooks: event.target.value.split("\n") })}
        />
      </label>
      <table>
        <thead>
          <tr>
            <th>Child text</th>
            <th>Statement</th>
            <th>Kind</th>
            <th>Target</th>
            <th>Priority</th>
            <th>Success</th>
            <th>Checks</th>
            <th>Skills</th>
            <th>Misconceptions</th>
            <th>Outcomes</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          {spec.items.map((goal, index) => (
            <tr key={goal.id}>
              <td>
                <input value={goal.child_text} onChange={(event) => updateGoal(index, { child_text: event.target.value })} />
              </td>
              <td>
                <textarea value={goal.statement} onChange={(event) => updateGoal(index, { statement: event.target.value })} />
              </td>
              <td>
                <select value={goal.kind} onChange={(event) => updateGoal(index, { kind: event.target.value as KcLearningGoal["kind"] })}>
                  {KINDS.map((kind) => (
                    <option key={kind}>{kind}</option>
                  ))}
                </select>
              </td>
              <td>
                <select
                  value={goal.target_level}
                  onChange={(event) => updateGoal(index, { target_level: Number(event.target.value) as 1 | 2 | 3 })}
                >
                  <option value={1}>1</option>
                  <option value={2}>2</option>
                  <option value={3}>3</option>
                </select>
              </td>
              <td>
                <select
                  value={goal.priority}
                  onChange={(event) => updateGoal(index, { priority: event.target.value as "core" | "stretch" })}
                >
                  <option value="core">Must-have</option>
                  <option value="stretch">Extra</option>
                </select>
              </td>
              <td>
                <textarea
                  value={goal.success?.line || ""}
                  onChange={(event) => updateGoal(index, { success: { ...goal.success, line: event.target.value } })}
                />
              </td>
              <td>
                <textarea
                  value={(goal.success?.checks || []).join("\n")}
                  onChange={(event) =>
                    updateGoal(index, { success: { ...goal.success, checks: event.target.value.split("\n") } })
                  }
                />
              </td>
              <td>
                <select
                  multiple
                  value={goal.skills || []}
                  onChange={(event) =>
                    updateGoal(index, { skills: Array.from(event.target.selectedOptions).map((option) => option.value) })
                  }
                >
                  {SKILLS.map((skill) => (
                    <option key={skill}>{skill}</option>
                  ))}
                </select>
              </td>
              <td>
                <textarea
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
              </td>
              <td>
                <input
                  value={(goal.outcome_ids || []).join(", ")}
                  onChange={(event) =>
                    updateGoal(index, {
                      outcome_ids: event.target.value
                        .split(",")
                        .map((item) => item.trim())
                        .filter(Boolean),
                    })
                  }
                />
              </td>
              <td>
                <button type="button" className="ghost" onClick={() => setSpec({ ...spec, items: moveItem(spec.items, index, -1) })}>
                  Up
                </button>
                <button type="button" className="ghost" onClick={() => setSpec({ ...spec, items: moveItem(spec.items, index, 1) })}>
                  Down
                </button>
                <button
                  type="button"
                  className="ghost"
                  onClick={() => setSpec({ ...spec, items: spec.items.filter((_, itemIndex) => itemIndex !== index) })}
                >
                  Remove
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <button
        type="button"
        className="button"
        onClick={() => setSpec({ ...spec, items: [...spec.items, emptyGoal(nextGoalId(spec.items))] })}
      >
        Add a goal
      </button>
      <h3>Fixed check</h3>
      <label>
        Question
        <input
          value={spec.fixed_check.question}
          onChange={(event) => setSpec({ ...spec, fixed_check: { ...spec.fixed_check, question: event.target.value } })}
        />
      </label>
      <label>
        Options, one per line
        <textarea
          rows={4}
          value={spec.fixed_check.options.join("\n")}
          onChange={(event) =>
            setSpec({ ...spec, fixed_check: { ...spec.fixed_check, options: event.target.value.split("\n") } })
          }
        />
      </label>
      <label>
        Answer index
        <input
          inputMode="numeric"
          value={spec.fixed_check.answer_index}
          onChange={(event) =>
            setSpec({ ...spec, fixed_check: { ...spec.fixed_check, answer_index: Number(event.target.value) || 0 } })
          }
        />
      </label>
      <label>
        Must-have goal
        <select
          value={spec.fixed_check.item_id}
          onChange={(event) => setSpec({ ...spec, fixed_check: { ...spec.fixed_check, item_id: event.target.value } })}
        >
          <option value="">Choose a goal</option>
          {coreGoals.map((goal) => (
            <option key={goal.id} value={goal.id}>
              {goal.id} {goal.child_text}
            </option>
          ))}
        </select>
      </label>
      <button type="button" className="button" disabled={busy} onClick={() => void saveSpec()}>
        Save goals
      </button>
      {problems.length ? (
        <ul aria-label="Lesson problems">
          {problems.map((problem) => (
            <li key={problem}>{problem}</li>
          ))}
        </ul>
      ) : null}
      <h3>Course outcomes</h3>
      {outcomes.map((outcome, index) => (
        <div key={outcome.id || index} className="kc-outcome-row">
          <label>
            {outcome.id || `o${index + 1}`}
            <input
              value={outcome.text}
              onChange={(event) =>
                setOutcomes(outcomes.map((item, itemIndex) => (itemIndex === index ? { ...item, text: event.target.value } : item)))
              }
            />
          </label>
          <button
            type="button"
            className="ghost"
            disabled={!canRemoveOutcome(outcomes.length)}
            onClick={() => setOutcomes(outcomes.filter((_, itemIndex) => itemIndex !== index))}
          >
            Remove
          </button>
        </div>
      ))}
      <button
        type="button"
        className="ghost"
        disabled={!canAddOutcome(outcomes.length)}
        onClick={() => setOutcomes([...outcomes, { id: "", text: "" }])}
      >
        Add an outcome
      </button>
      <button type="button" className="button" disabled={busy} onClick={() => void saveOutcomes()}>
        Save outcomes
      </button>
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
