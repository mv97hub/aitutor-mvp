"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";

import { api } from "@/lib/api";
import type { KcComponent, KcCourse } from "@/lib/kc";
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
import { cleanVideoLinks, videoLinksFrom } from "@/lib/video-links";

function DepthLines({
  basic,
  deeper,
  expert,
  onChange,
}: {
  basic: string;
  deeper: string;
  expert: string;
  onChange: (patch: { basic?: string; deeper?: string; expert?: string }) => void;
}) {
  return (
    <div className="kc-depth-lines">
      <label>
        Basic (Big Picture)
        <textarea rows={3} value={basic} onChange={(event) => onChange({ basic: event.target.value })} />
      </label>
      <label>
        Deeper (Why &amp; Use)
        <textarea rows={3} value={deeper} onChange={(event) => onChange({ deeper: event.target.value })} />
      </label>
      <label>
        Expert (Limits &amp; Teach)
        <textarea rows={3} value={expert} onChange={(event) => onChange({ expert: event.target.value })} />
      </label>
    </div>
  );
}

export function KcGoalsEditor({ course, component }: { course: KcCourse; component: KcComponent }) {
  const router = useRouter();
  const [spec, setSpec] = useState<KcLearningSpec>(() => specFromComponent(component.learning_spec, course.audience));
  const [videoLinks, setVideoLinks] = useState<string[]>(() => {
    const stored = videoLinksFrom(component.video_links);
    return stored.length ? stored : [""];
  });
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

  function updateKeyItem(index: number, patch: Partial<KcKeyItem>) {
    setSpec((current) => ({
      ...current,
      key_items: current.key_items.map((item, itemIndex) => (itemIndex === index ? { ...item, ...patch } : item)),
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
      setSpec(specFromComponent(saved.learning_spec, course.audience));
      setProblems(saved.problems);
    } catch (err) {
      setError(err instanceof Error ? err.message : "The outcomes did not save.");
    } finally {
      setBusy(false);
    }
  }

  async function saveVideoLinks() {
    const cleaned = cleanVideoLinks(videoLinks);
    if (cleaned.problem) {
      setError(cleaned.problem);
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const saved = await api<{ video_links: string[] }>(`/kc/nodes/${component.id}/video-links`, {
        method: "PUT",
        body: JSON.stringify({ video_links: cleaned.links }),
      });
      const next = videoLinksFrom(saved.video_links);
      setVideoLinks(next.length ? next : [""]);
      router.refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "The video links did not save.");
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
      {(course.maps ?? []).length ? (
        <fieldset>
          <legend>Stored maps for this lesson</legend>
          {(course.maps ?? []).map((raw) => {
            const item = raw as { id?: string; title?: string };
            const id = String(item.id || "");
            const checked = (spec.map_ids ?? []).includes(id);
            return (
              <label key={id}>
                <input
                  type="checkbox"
                  checked={checked}
                  onChange={() =>
                    setSpec({
                      ...spec,
                      map_ids: checked ? (spec.map_ids ?? []).filter((mapId) => mapId !== id) : [...(spec.map_ids ?? []), id],
                    })
                  }
                />
                {item.title || id}
              </label>
            );
          })}
        </fieldset>
      ) : null}
      <fieldset className="kc-video-links">
        <legend>Video links, optional</legend>
        <p className="ds-quiet">YouTube or another http(s) video URL. Leave blank if this lesson has no video.</p>
        {videoLinks.map((link, index) => (
          <div key={`video-${index}`} className="kc-video-link-row">
            <label>
              Link {index + 1}
              <input
                value={link}
                inputMode="url"
                placeholder="https://"
                onChange={(event) =>
                  setVideoLinks((current) =>
                    current.map((item, itemIndex) => (itemIndex === index ? event.target.value : item)),
                  )
                }
              />
            </label>
            <button
              type="button"
              className="ghost"
              onClick={() =>
                setVideoLinks((current) => {
                  const next = current.filter((_, itemIndex) => itemIndex !== index);
                  return next.length ? next : [""];
                })
              }
            >
              Remove
            </button>
          </div>
        ))}
        <div className="kc-pipeline-actions">
          <button type="button" className="button" onClick={() => setVideoLinks((current) => [...current, ""])}>
            Add a video link
          </button>
          <button type="button" className="button" disabled={busy} onClick={() => void saveVideoLinks()}>
            Save video links
          </button>
        </div>
      </fieldset>
      <label>
        Finish depth
        <select
          value={spec.finish_depth}
          onChange={(event) => setSpec({ ...spec, finish_depth: finishDepth(event.target.value) as KcFinishDepth })}
        >
          {FINISH_DEPTH_WORDS.map((item) => (
            <option key={item.value} value={item.value}>
              {item.label}
            </option>
          ))}
        </select>
      </label>
      <p className="ds-quiet">The learner can finish at this depth, or keep digging. The audience drafts it. You can change it.</p>
      <h3>Outcomes</h3>
      <p className="ds-quiet">One sentence in the learner&apos;s words. This is the key success for the component.</p>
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
          <DepthLines
            basic={goal.basic}
            deeper={goal.deeper}
            expert={goal.expert}
            onChange={(patch) => updateGoal(index, patch)}
          />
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
      <h3>Key items</h3>
      <p className="ds-quiet">Short teaching points. Each one has Basic, Deeper, and Expert lines. They are not a second scored list.</p>
      {spec.key_items.map((item, index) => (
        <article key={`key-${index}`} className="kc-outcome-card">
          <label>
            Key item {index + 1}
            <input value={item.text} onChange={(event) => updateKeyItem(index, { text: event.target.value })} />
          </label>
          <DepthLines
            basic={item.basic}
            deeper={item.deeper}
            expert={item.expert}
            onChange={(patch) => updateKeyItem(index, patch)}
          />
          <div className="kc-pipeline-actions">
            <button
              type="button"
              className="ghost"
              onClick={() => setSpec({ ...spec, key_items: moveItem(spec.key_items, index, -1) })}
            >
              Up
            </button>
            <button
              type="button"
              className="ghost"
              onClick={() => setSpec({ ...spec, key_items: moveItem(spec.key_items, index, 1) })}
            >
              Down
            </button>
            <button
              type="button"
              className="ghost"
              onClick={() => setSpec({ ...spec, key_items: spec.key_items.filter((_, itemIndex) => itemIndex !== index) })}
            >
              Remove
            </button>
          </div>
        </article>
      ))}
      <button
        type="button"
        className="button"
        onClick={() => setSpec({ ...spec, key_items: [...spec.key_items, emptyKeyItem()] })}
      >
        Add a key item
      </button>
      <button id="kc-save-outcomes" type="button" className="button" disabled={busy} onClick={() => void saveSpec()}>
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
