"use client";

import { useEffect, useRef, useState } from "react";

import { api } from "@/lib/api";
import type { KcBlueprint, KcPipeline } from "@/lib/kc";
import { addComponent, addUnit, editComponent, editOutcomes, editUnit, moveComponent, removeComponent, removeUnit } from "@/lib/kc-blueprint-edit";
import { pipelineAction, stageRunner } from "@/lib/kc-pipeline";
import { parentModelFailure, providerErrorKind } from "@/lib/kc-stage";
import { specFromComponent } from "@/lib/kc-goals";
import { holdModelSave, releaseModelSave } from "@/lib/parent-describe";
import {
  nextLessonTitle,
  outlineLessonCount,
  outlineProgressLabel,
  outlineRetryNote,
  outlineWaitNote,
  parentOutlineProblem,
  pipelineWithOutline,
} from "@/lib/parent-outline";

type OutlineLesson = {
  title: string;
  learning_spec?: Record<string, unknown>;
};

type Proposal = {
  reply: string;
  changes: string[];
  proposal: unknown;
};

type Slot = {
  ready: (pipeline: KcPipeline) => void;
  fail: (message: string) => void;
  progress: (count: number) => void;
  status: (text: string) => void;
  start: () => void;
  idle: () => void;
};

const slots = new Map<string, Slot>();
const plans = new Map<string, Promise<void>>();
const loadedPlans = new Map<string, KcPipeline>();

function lessonTotal(blueprint: KcBlueprint | null): number {
  if (!blueprint) return 0;
  return blueprint.units.reduce((total, unit) => total + unit.components.length, 0);
}

export function ParentOutline({
  courseId,
  model,
  editable,
  goalsCourse = true,
  lessons = [],
  onBack,
  onDescribe,
  onBuild,
  beginModelWork,
  endModelWork,
}: {
  courseId: string;
  model: string | null;
  editable: boolean;
  goalsCourse?: boolean;
  lessons?: OutlineLesson[];
  onBack: () => void;
  onDescribe: () => void;
  onBuild: () => void;
  beginModelWork: () => Promise<void>;
  endModelWork: () => void;
}) {
  const [pipeline, setPipeline] = useState<KcPipeline | null>(null);
  const [draft, setDraft] = useState<KcBlueprint | null>(null);
  const [loading, setLoading] = useState(true);
  const [planning, setPlanning] = useState(false);
  const [planned, setPlanned] = useState(0);
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");
  const [note, setNote] = useState("");
  const [chat, setChat] = useState("");
  const [pending, setPending] = useState<Proposal | null>(null);
  const [sending, setSending] = useState(false);
  const draftRef = useRef(draft);
  const savedRef = useRef<KcBlueprint | null>(null);
  const skipSave = useRef(true);
  const started = useRef(false);
  const appliedCache = useRef(false);
  draftRef.current = draft;

  function show(next: KcPipeline) {
    const ready = pipelineWithOutline(next);
    setPipeline(ready);
    setError("");
    if (ready.blueprint) {
      setPlanning(false);
      setLoading(false);
      skipSave.current = true;
      savedRef.current = ready.blueprint;
      setDraft(ready.blueprint);
      setPlanned((current) => outlineLessonCount(current, lessonTotal(ready.blueprint)));
    } else {
      setDraft(null);
    }
  }

  useEffect(() => {
    const slot: Slot = {
      ready: (next) => show(next),
      fail: (message) => {
        setPlanning(false);
        setLoading(false);
        setError(message);
      },
      progress: (count) => setPlanned((current) => outlineLessonCount(current, count)),
      status: (text) => setStatus(text),
      start: () => {
        setLoading(false);
        setPlanning(true);
        setStatus("");
      },
      idle: () => {
        setLoading(false);
        setPlanning(false);
      },
    };
    slots.set(courseId, slot);
    const cached = loadedPlans.get(courseId);
    if (cached && !appliedCache.current) {
      appliedCache.current = true;
      slot.ready(cached);
    }
    return () => {
      if (slots.get(courseId) === slot) slots.delete(courseId);
    };
  });

  useEffect(() => {
    if (started.current) return;
    started.current = true;
    const key = `${courseId}:plan`;
    const existing = plans.get(key);
    const run =
      existing ??
      (async () => {
        holdModelSave(courseId);
        try {
          const loaded = pipelineWithOutline(
            await api<KcPipeline>(`/kc/courses/${courseId}/pipeline`, { signal: AbortSignal.timeout(60_000) }),
          );
          loadedPlans.set(courseId, loaded);
          slots.get(courseId)?.ready(loaded);
          if (loaded.blueprint || !model || !editable || loaded.next?.stage !== "blueprint") {
            if (!loaded.blueprint) slots.get(courseId)?.idle();
            return;
          }
          slots.get(courseId)?.start();
          await beginModelWork();
          const runner = stageRunner(courseId, model, () => 0);
          const next = await runner({ stage: "blueprint", unit: null }, (event) => {
            if (event.type === "progress") slots.get(courseId)?.progress(event.items);
            if (event.type === "retry") slots.get(courseId)?.status(outlineRetryNote(event.kind));
          });
          loadedPlans.set(courseId, pipelineWithOutline(next));
          slots.get(courseId)?.ready(next);
          slots.get(courseId)?.status("");
        } catch (err) {
          slots.get(courseId)?.fail(parentModelFailure(providerErrorKind(err), err));
        } finally {
          releaseModelSave(courseId);
          endModelWork();
        }
      })();
    if (!existing) plans.set(key, run);
    void run.finally(() => {
      if (plans.get(key) === run) plans.delete(key);
    });
    // Plan once when the outline opens and nothing is saved yet.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [courseId]);

  useEffect(() => {
    if (!draft || !editable || planning) return;
    if (skipSave.current) {
      skipSave.current = false;
      return;
    }
    const timer = window.setTimeout(() => {
      void saveOutline(false);
    }, 400);
    return () => window.clearTimeout(timer);
    // draft is saved after the parent stops typing.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [draft, editable, planning]);

  async function saveOutline(approve: boolean) {
    const current = draftRef.current;
    if (!current) return;
    try {
      const sent = JSON.stringify(current);
      const next = pipelineWithOutline(await pipelineAction(courseId, "blueprint", { blueprint: current, approve }));
      setPipeline(next);
      if (!approve && next.blueprint) {
        savedRef.current = next.blueprint;
        if (JSON.stringify(draftRef.current) === sent) {
          skipSave.current = true;
          setDraft(next.blueprint);
        }
      }
      setError("");
      setNote(approve ? "" : "All changes saved");
      if (approve) onBuild();
    } catch (err) {
      const message = err instanceof Error ? err.message : "The outline could not be saved.";
      setNote("");
      setError(parentOutlineProblem(message));
      if (savedRef.current) {
        skipSave.current = true;
        setDraft(savedRef.current);
      }
    }
  }

  async function sendChat() {
    const text = chat.trim();
    if (!text || !model || sending) return;
    setSending(true);
    setError("");
    setPending(null);
    holdModelSave(courseId);
    try {
      const response = await fetch("/api/kc/course-draft", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          action: "chat",
          course_id: courseId,
          model,
          messages: [{ role: "user", content: text }],
        }),
      });
      const body = (await response.json()) as {
        error?: string;
        reply?: string;
        changes?: string[];
        proposal?: unknown;
      };
      if (!response.ok || body.error) {
        const reason = body.error || "That change could not be read.";
        setError(parentModelFailure(providerErrorKind(reason), reason));
        return;
      }
      setPending({ reply: body.reply || "", changes: body.changes ?? [], proposal: body.proposal });
      setChat("");
    } catch (err) {
      setError(parentModelFailure(providerErrorKind(err), err));
    } finally {
      releaseModelSave(courseId);
      setSending(false);
    }
  }

  async function applyChat() {
    if (!pending?.proposal) return;
    setSending(true);
    setError("");
    try {
      const response = await fetch("/api/kc/course-draft", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          action: "chat-apply",
          course_id: courseId,
          proposal: pending.proposal,
          outline_only: true,
        }),
      });
      const body = (await response.json()) as { error?: string; pipeline?: KcPipeline };
      if (!response.ok || body.error || !body.pipeline) {
        const reason = body.error || "That change could not be saved.";
        setError(parentModelFailure(providerErrorKind(reason), reason));
        return;
      }
      show(body.pipeline);
      setPending(null);
      setNote("All changes saved");
    } catch (err) {
      setError(parentModelFailure(providerErrorKind(err), err));
    } finally {
      setSending(false);
    }
  }

  const blocked = !editable || planning || sending || loading;
  const waiting = Boolean(pipeline && !pipeline.blueprint && !planning && !loading);
  const showingWait = !draft && !error && (loading || planning);
  const lessonByTitle = new Map(lessons.map((lesson) => [lesson.title.trim().toLowerCase(), lesson]));
  const needsDescribe = pipeline?.stage === "brief" || pipeline?.stage === "questions";
  const needsStandards = pipeline?.stage === "standards";

  return (
    <div className="parent-outline">
      <form
        className="parent-outline-chat"
        onSubmit={(event) => {
          event.preventDefault();
          void sendChat();
        }}
      >
        <label className="learn-field">
          <span>Ask for a change</span>
          <textarea
            rows={3}
            value={chat}
            disabled={blocked || !model || !draft}
            placeholder="For example, split the first unit into two lessons."
            onChange={(event) => setChat(event.target.value)}
          />
        </label>
        <button className="learn-btn" type="submit" disabled={blocked || !model || !draft || chat.trim().length === 0}>
          {sending ? "Working…" : "Show the change"}
        </button>
        {pending ? (
          <div className="parent-describe-card" role="status">
            <p>{pending.reply}</p>
            {pending.changes.length > 0 ? (
              <ul>
                {pending.changes.map((line) => (
                  <li key={line}>{line}</li>
                ))}
              </ul>
            ) : (
              <p className="learn-quiet">Nothing in the outline would change.</p>
            )}
            <div className="parent-describe-actions">
              <button className="learn-btn primary" type="button" disabled={sending} onClick={() => void applyChat()}>
                Apply
              </button>
              <button className="learn-btn" type="button" disabled={sending} onClick={() => setPending(null)}>
                Decline
              </button>
            </div>
          </div>
        ) : null}
      </form>

      {showingWait ? (
        <div className="parent-outline-wait" role="status" aria-live="polite">
          <p>{planning ? outlineProgressLabel(planned) : "Loading the outline…"}</p>
          <p>{outlineWaitNote()}</p>
          {status ? <p>{status}</p> : null}
          <progress
            className="parent-describe-progress"
            aria-label={planning ? "Planning the lessons" : "Loading the outline"}
          />
        </div>
      ) : null}
      {draft && !planning ? (
        <div role="status">
          <p>{outlineProgressLabel(lessonTotal(draft))}</p>
        </div>
      ) : null}
      {error ? (
        <div className="banner" role="alert">
          <p>{error}</p>
        </div>
      ) : null}
      {note ? <p className="learn-quiet">{note}</p> : null}

      {needsDescribe ? (
        <p>Finish Describe before the outline can be planned.</p>
      ) : null}
      {needsStandards ? (
        <div className="parent-describe-thread">
          <p>Check these statements. Then the outline can be planned.</p>
          <ul>
            {(pipeline?.standards ?? []).map((item) => (
              <li key={item.code}>
                <strong>{item.code}</strong> {item.text}
              </li>
            ))}
          </ul>
          <button
            className="learn-btn"
            type="button"
            disabled={!editable || !model}
            onClick={() => {
              void pipelineAction(courseId, "standards", { statements: pipeline?.standards ?? [], confirm: true })
                .then(() => planAgain())
                .catch((err: unknown) => setError(err instanceof Error ? err.message : "Those statements could not be saved."));
            }}
          >
            Use these statements
          </button>
        </div>
      ) : null}

      {waiting && !needsDescribe && !needsStandards ? (
        <div className="parent-describe-thread">
          <p>{model ? "The outline is not planned yet." : "The outline is not planned yet. Planning stays off until a model is set up."}</p>
          {model ? (
            <button className="learn-btn primary" type="button" disabled={!editable} onClick={() => void planAgain()}>
              Plan the outline
            </button>
          ) : null}
        </div>
      ) : null}

      {draft ? (
        <div className="parent-outline-plan">
          {goalsCourse ? (
            <p className="learn-quiet">
              Each lesson gets its own outcomes, key items, and Basic, Deeper, and Expert lines when the lessons are
              built. You can edit those on Review. This step is the units and lesson titles.
            </p>
          ) : (
            <label className="learn-field">
              <span>By the end</span>
              <textarea
                rows={3}
                value={(draft.outcomes ?? []).join("\n")}
                disabled={blocked}
                onChange={(event) => setDraft(editOutcomes(draft, event.target.value))}
              />
            </label>
          )}
          {draft.units.map((unit, unitIndex) => (
            <section key={`${unitIndex}-${unit.components.map((item) => item.code).join(",")}`} className="parent-outline-unit">
              <div className="parent-outline-row">
                <h2>Unit {unitIndex + 1}</h2>
                <button
                  className="learn-btn"
                  type="button"
                  disabled={blocked || draft.units.length < 2 || lessonTotal(draft) - unit.components.length < 2}
                  title={lessonTotal(draft) - unit.components.length < 2 ? "A course keeps at least two lessons." : undefined}
                  onClick={() => setDraft(removeUnit(draft, unitIndex))}
                >
                  Remove unit
                </button>
              </div>
              <label className="learn-field">
                <span>Unit name</span>
                <input
                  aria-label={`Unit ${unitIndex + 1} name`}
                  value={unit.title}
                  disabled={blocked}
                  onChange={(event) => setDraft(editUnit(draft, unitIndex, { title: event.target.value }))}
                />
              </label>
              <ol>
                {unit.components.map((item, index) => {
                  const spot = { unit: unitIndex, index };
                  const atStart = unitIndex === 0 && index === 0;
                  const atEnd = unitIndex === draft.units.length - 1 && index === unit.components.length - 1;
                  return (
                    <li key={item.code || `new-${unitIndex}-${index}`}>
                      <label className="learn-field">
                        <span>Lesson</span>
                        <input
                          aria-label={`Lesson ${index + 1} in unit ${unitIndex + 1}`}
                          value={item.title}
                          disabled={blocked}
                          onChange={(event) => setDraft(editComponent(draft, spot, { title: event.target.value }))}
                        />
                      </label>
                      <label className="learn-field">
                        <span>What this lesson teaches</span>
                        <input
                          aria-label={`Summary for lesson ${index + 1} in unit ${unitIndex + 1}`}
                          value={item.summary}
                          disabled={blocked}
                          onChange={(event) => setDraft(editComponent(draft, spot, { summary: event.target.value }))}
                        />
                      </label>
                      {goalsCourse ? <LessonGoals lesson={lessonByTitle.get(item.title.trim().toLowerCase())} /> : null}
                      <div className="parent-describe-actions">
                        <button
                          className="learn-btn"
                          type="button"
                          aria-label={`Move ${item.title || "lesson"} up`}
                          disabled={blocked || atStart}
                          onClick={() => setDraft(moveComponent(draft, spot, -1))}
                        >
                          Move up
                        </button>
                        <button
                          className="learn-btn"
                          type="button"
                          aria-label={`Move ${item.title || "lesson"} down`}
                          disabled={blocked || atEnd}
                          onClick={() => setDraft(moveComponent(draft, spot, 1))}
                        >
                          Move down
                        </button>
                        <button
                          className="learn-btn"
                          type="button"
                          disabled={blocked || lessonTotal(draft) <= 2}
                          title={lessonTotal(draft) <= 2 ? "A course keeps at least two lessons." : undefined}
                          onClick={() => setDraft(removeComponent(draft, spot))}
                        >
                          Remove
                        </button>
                      </div>
                    </li>
                  );
                })}
              </ol>
              <button
                className="learn-btn"
                type="button"
                disabled={blocked}
                onClick={() =>
                  setDraft(
                    addComponent(
                      draft,
                      unitIndex,
                      nextLessonTitle(draft.units.flatMap((group) => group.components.map((row) => row.title))),
                    ),
                  )
                }
              >
                Add a lesson
              </button>
            </section>
          ))}
          <button
            className="learn-btn"
            type="button"
            disabled={blocked}
            onClick={() => {
              const title = nextLessonTitle(draft.units.flatMap((group) => group.components.map((row) => row.title)));
              const added = addUnit(draft);
              const unit = added.units[added.units.length - 1];
              if (unit?.components[0]) unit.components[0] = { ...unit.components[0], title };
              setDraft(added);
            }}
          >
            Add a unit
          </button>
        </div>
      ) : null}

      <div className="parent-courses-actions">
        <button className="learn-btn" type="button" onClick={needsDescribe ? onDescribe : onBack}>
          ← Back
        </button>
        <button
          className="learn-btn primary"
          type="button"
          disabled={!editable || !draft || planning || sending}
          onClick={() => void saveOutline(true)}
        >
          Looks good. Build the lessons
        </button>
      </div>
    </div>
  );

  async function planAgain() {
    if (!model) return;
    setPlanning(true);
    setError("");
    setPlanned(0);
    holdModelSave(courseId);
    try {
      await beginModelWork();
      const runner = stageRunner(courseId, model, () => 0);
      const next = await runner({ stage: "blueprint", unit: null }, (event) => {
        if (event.type === "progress") setPlanned((current) => outlineLessonCount(current, event.items));
        if (event.type === "retry") setStatus(outlineRetryNote(event.kind));
      });
      loadedPlans.set(courseId, pipelineWithOutline(next));
      show(next);
    } catch (err) {
      setPlanning(false);
      setError(parentModelFailure(providerErrorKind(err), err));
    } finally {
      releaseModelSave(courseId);
      endModelWork();
    }
  }
}

function LessonGoals({ lesson }: { lesson: OutlineLesson | undefined }) {
  if (!lesson?.learning_spec || Object.keys(lesson.learning_spec).length === 0) return null;
  const spec = specFromComponent(lesson.learning_spec);
  const finish = spec.finish_depth === "expert" ? "Expert" : spec.finish_depth === "basic" ? "Basic" : "Deeper";
  return (
    <div className="parent-outline-goals">
      <p className="learn-quiet">Finish at {finish}</p>
      {spec.outcomes.length > 0 ? (
        <ul>
          {spec.outcomes.map((goal) => (
            <li key={goal.id}>
              {goal.text || "Outcome"}
              {goal.basic || goal.deeper || goal.expert
                ? ` · Basic: ${goal.basic || "—"} · Deeper: ${goal.deeper || "—"} · Expert: ${goal.expert || "—"}`
                : ""}
            </li>
          ))}
        </ul>
      ) : (
        <p className="learn-quiet">This lesson has no outcomes yet.</p>
      )}
      {spec.key_items.length > 0 ? (
        <p className="learn-quiet">
          Key items: {spec.key_items.map((item) => item.text).filter(Boolean).join("; ")}
        </p>
      ) : null}
    </div>
  );
}
