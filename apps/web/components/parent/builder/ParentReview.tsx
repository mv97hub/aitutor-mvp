"use client";

import { useEffect, useRef, useState } from "react";

import { api } from "@/lib/api";
import type { KcPipeline } from "@/lib/kc";
import { stageRunner } from "@/lib/kc-pipeline";
import { parentModelFailure, providerErrorKind } from "@/lib/kc-stage";
import { writeLessons } from "@/lib/parent-activities";
import { holdModelSave, releaseModelSave } from "@/lib/parent-describe";
import { REFINE_SHORTCUTS, tickedLessons, type RefineScope } from "@/lib/parent-refine";
import {
  ACTIVITY_CAP,
  ACTIVITY_NAMES,
  LESSON_TYPES,
  activityName,
  activityText,
  blankActivity,
  childLines,
  lessonTypeName,
  moveItem,
  reviewChecks,
  withActivityText,
} from "@/lib/parent-review";

type Activity = { id: string; type: string; data: Record<string, unknown>; claim_ids?: string[] };

type Lesson = {
  id: string;
  code: string;
  title: string;
  mastery_spec?: { archetype?: string; claims?: { id: string; statement: string }[] };
  blocks?: Activity[];
};

type CourseBody = { allowed_block_types?: string[]; components?: Lesson[] };

type ProposalLesson = {
  id: string;
  code: string;
  title: string;
  change: string;
  blocks: Activity[] | null;
  switched_off: string[];
};

type Proposal = { scope: RefineScope; summary: string; lessons: ProposalLesson[] };

export function ParentReview({
  courseId,
  model,
  editable,
  onBack,
  beginModelWork,
  endModelWork,
  onAllowType,
}: {
  courseId: string;
  model: string | null;
  editable: boolean;
  onBack: () => void;
  beginModelWork: () => Promise<void>;
  endModelWork: () => void;
  onAllowType?: (type: string) => void;
}) {
  const [lessons, setLessons] = useState<Lesson[]>([]);
  const [allowed, setAllowed] = useState<string[]>([]);
  const [checks, setChecks] = useState(() => reviewChecks(null));
  const [addType, setAddType] = useState("explanation");
  const [openId, setOpenId] = useState("");
  const [error, setError] = useState("");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [refineText, setRefineText] = useState("");
  const [refineScope, setRefineScope] = useState<RefineScope>("lesson");
  const [proposal, setProposal] = useState<Proposal | null>(null);
  const [ticks, setTicks] = useState<Record<string, boolean>>({});
  const [undoIds, setUndoIds] = useState<string[]>([]);
  const [refining, setRefining] = useState(false);
  const [refineError, setRefineError] = useState("");
  const refineAlert = useRef<HTMLDivElement>(null);
  const saved = useRef<Record<string, Activity[]>>({});
  const timer = useRef<number | null>(null);

  async function load() {
    const [course, pipeline, undo] = await Promise.all([
      api<CourseBody>(`/kc/courses/${courseId}`),
      api<KcPipeline>(`/kc/courses/${courseId}/pipeline`),
      api<{ undo: string[] }>(`/kc/courses/${courseId}/refine`).catch(() => ({ undo: [] as string[] })),
    ]);
    const rows = course.components ?? [];
    setLessons(rows);
    setAllowed(course.allowed_block_types ?? []);
    setChecks(reviewChecks(pipeline.review?.checks));
    setUndoIds(undo.undo ?? []);
    setOpenId((current) => (current && rows.some((item) => item.id === current) ? current : rows[0]?.id ?? ""));
    saved.current = Object.fromEntries(rows.map((item) => [item.id, item.blocks ?? []]));
  }

  useEffect(() => {
    let live = true;
    void load().catch((err: unknown) => {
      if (live) setError(err instanceof Error ? err.message : "The review could not be opened.");
    });
    return () => {
      live = false;
    };
    // Load the lessons and the course checks once.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [courseId]);

  useEffect(() => {
    return () => {
      if (timer.current) window.clearTimeout(timer.current);
    };
  }, []);

  const open = lessons.find((item) => item.id === openId) ?? null;
  const blocks = open?.blocks ?? [];
  const addTypes = (allowed.length ? allowed : Object.keys(ACTIVITY_NAMES)).filter((type) => ACTIVITY_NAMES[type]);

  function replace(lessonId: string, next: Activity[]) {
    setLessons((current) => current.map((item) => (item.id === lessonId ? { ...item, blocks: next } : item)));
  }

  async function store(lessonId: string, next: Activity[]) {
    if (timer.current) window.clearTimeout(timer.current);
    replace(lessonId, next);
    try {
      const body = await api<{ blocks: Activity[] }>(`/kc/nodes/${lessonId}/activities`, {
        method: "PUT",
        body: JSON.stringify({ blocks: next }),
      });
      saved.current[lessonId] = body.blocks;
      replace(lessonId, body.blocks);
      setError("");
    } catch (err) {
      replace(lessonId, saved.current[lessonId] ?? []);
      setError(parentModelFailure(providerErrorKind(err), err));
    }
  }

  function queueText(lessonId: string, index: number, value: string) {
    let next: Activity[] = [];
    setLessons((current) =>
      current.map((item) => {
        if (item.id !== lessonId) return item;
        next = (item.blocks ?? []).map((block, blockIndex) =>
          blockIndex === index ? { ...block, data: withActivityText(block.type, block.data, value) } : block,
        );
        return { ...item, blocks: next };
      }),
    );
    if (timer.current) window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => {
      void store(lessonId, next);
    }, 400);
  }

  async function changeType(lesson: Lesson, archetype: string) {
    if (!editable || !archetype || archetype === (lesson.mastery_spec?.archetype || "")) return;
    setBusy(true);
    setError("");
    setNote("");
    try {
      await api(`/kc/nodes/${lesson.id}/lesson-type`, {
        method: "POST",
        body: JSON.stringify({ archetype }),
      });
      if (model) {
        holdModelSave(courseId);
        await beginModelWork();
        try {
          const response = await fetch("/api/kc/course-draft", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              action: "lesson",
              course_id: courseId,
              node_id: lesson.id,
              model,
            }),
          });
          const body = (await response.json()) as { error?: string };
          if (!response.ok || body.error) throw new Error(body.error || "This lesson could not be written.");
        } finally {
          releaseModelSave(courseId);
          endModelWork();
        }
      } else {
        setNote("Writing stays off until a model is set up. The lesson type is saved.");
      }
      await load();
    } catch (err) {
      setError(parentModelFailure(providerErrorKind(err), err));
      await load().catch(() => undefined);
    } finally {
      setBusy(false);
    }
  }

  async function propose() {
    if (!open || !refineText.trim()) return;
    if (!model) {
      setRefineError("This model could not be used. Please tell the person who runs this site.");
      return;
    }
    setRefining(true);
    setRefineError("");
    setProposal(null);
    holdModelSave(courseId);
    try {
      await beginModelWork();
      const response = await fetch("/api/kc/course-draft", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          action: "refine",
          course_id: courseId,
          node_id: open.id,
          model,
          scope: refineScope,
          message: refineText.trim(),
        }),
      });
      const body = (await response.json()) as Proposal & { error?: string };
      if (!response.ok || body.error || !body.lessons) throw new Error(body.error || "That change could not be read.");
      setProposal(body);
      setTicks(Object.fromEntries(body.lessons.map((lesson) => [lesson.id, true])));
    } catch (err) {
      setRefineError(parentModelFailure(providerErrorKind(err), err));
    } finally {
      releaseModelSave(courseId);
      endModelWork();
      setRefining(false);
    }
  }

  async function applyProposal() {
    if (!proposal) return;
    const chosen = tickedLessons(proposal.lessons, ticks);
    if (!chosen.length) return;
    if (!model) {
      setRefineError("This model could not be used. Please tell the person who runs this site.");
      return;
    }
    setRefining(true);
    setRefineError("");
    holdModelSave(courseId);
    try {
      await beginModelWork();
      const result = await writeLessons(chosen, async (lesson) => {
        let next = lesson.blocks;
        if (!next) {
          const response = await fetch("/api/kc/course-draft", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              action: "refine",
              course_id: courseId,
              node_id: lesson.id,
              model,
              scope: "lesson",
              message: lesson.change || refineText.trim(),
            }),
          });
          const body = (await response.json()) as Proposal & { error?: string };
          if (!response.ok || body.error) throw new Error(body.error || "This lesson could not be written.");
          next = body.lessons?.[0]?.blocks ?? null;
        }
        if (!next?.length) throw new Error("The new lesson needs its activities.");
        await api(`/kc/nodes/${lesson.id}/refine`, { method: "POST", body: JSON.stringify({ blocks: next }) });
      }, 2);
      if (result.failed.length) {
        const reason = result.failed[0]?.error;
        setRefineError(parentModelFailure(providerErrorKind(reason), reason));
      } else {
        setProposal(null);
        try {
          const runner = stageRunner(courseId, model, () => 0);
          await runner({ stage: "review", unit: null }, () => undefined);
        } catch (err) {
          setRefineError(parentModelFailure(providerErrorKind(err), err));
        }
      }
      await load();
    } catch (err) {
      setRefineError(parentModelFailure(providerErrorKind(err), err));
    } finally {
      releaseModelSave(courseId);
      endModelWork();
      setRefining(false);
    }
  }

  async function undoLesson(lessonId: string) {
    setRefining(true);
    setRefineError("");
    try {
      await api(`/kc/nodes/${lessonId}/refine/undo`, { method: "POST" });
      await load();
    } catch (err) {
      setRefineError(parentModelFailure(providerErrorKind(err), err));
    } finally {
      setRefining(false);
    }
  }

  async function allow(type: string) {
    try {
      await api(`/kc/courses/${courseId}/refine/allow`, { method: "POST", body: JSON.stringify({ type }) });
      onAllowType?.(type);
      setProposal((current) =>
        current
          ? {
              ...current,
              lessons: current.lessons.map((lesson) => ({
                ...lesson,
                switched_off: lesson.switched_off.filter((item) => item !== type),
              })),
            }
          : current,
      );
    } catch (err) {
      setRefineError(parentModelFailure(providerErrorKind(err), err));
    }
  }

  useEffect(() => {
    if (refineError) refineAlert.current?.scrollIntoView({ block: "nearest" });
  }, [refineError]);

  const chosen = proposal ? tickedLessons(proposal.lessons, ticks) : [];
  const heldTypes = [...new Set(chosen.flatMap((lesson) => lesson.switched_off))];

  return (
    <div className="parent-review">
      <section className="parent-review-checks" aria-label="Course checks">
        <h2>Course checks</h2>
        <ul>
          {checks.map((item) => (
            <li key={item.name}>{item.sentence}</li>
          ))}
        </ul>
      </section>

      {note ? <p className="learn-quiet">{note}</p> : null}
      {error ? (
        <div className="banner" role="alert">
          <p>{error}</p>
        </div>
      ) : null}

      {lessons.length === 0 ? <p>The lessons appear here after they are written.</p> : null}

      {lessons.length > 0 ? (
        <ul className="parent-review-lessons">
          {lessons.map((lesson) => (
            <li key={lesson.id}>
              <button
                type="button"
                aria-current={lesson.id === openId ? "true" : undefined}
                onClick={() => setOpenId(lesson.id)}
              >
                <span>{lesson.title || "Lesson"}</span>
                <small>{lessonTypeName(lesson.mastery_spec?.archetype || "") || "Type not chosen"}</small>
              </button>
            </li>
          ))}
        </ul>
      ) : null}

      {open ? (
        <section className="parent-review-lesson" aria-label={open.title || "Lesson"}>
          <div className="parent-review-activity-head">
            <h2>{open.title || "Lesson"}</h2>
            {undoIds.includes(open.id) ? (
              <button className="learn-btn" type="button" disabled={!editable || refining} onClick={() => void undoLesson(open.id)}>
                Undo
              </button>
            ) : null}
          </div>
          <label className="parent-review-type">
            <span>Lesson type</span>
            <select
              aria-label="Lesson type"
              value={open.mastery_spec?.archetype || ""}
              disabled={!editable || busy}
              onChange={(event) => void changeType(open, event.target.value)}
            >
              <option value="" disabled>
                Choose a type
              </option>
              {LESSON_TYPES.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.label}
                </option>
              ))}
            </select>
          </label>
          <ol className="parent-review-activities">
            {blocks.map((block, index) => (
              <li key={block.id || index} className="parent-review-activity">
                <div className="parent-review-activity-head">
                  <strong>
                    {index + 1}. {activityName(block.type)}
                  </strong>
                  <div>
                    <button
                      className="learn-btn"
                      type="button"
                      aria-label={`Move activity ${index + 1} up`}
                      disabled={!editable || index === 0 || busy}
                      onClick={() => void store(open.id, moveItem(blocks, index, -1))}
                    >
                      Up
                    </button>
                    <button
                      className="learn-btn"
                      type="button"
                      aria-label={`Move activity ${index + 1} down`}
                      disabled={!editable || index === blocks.length - 1 || busy}
                      onClick={() => void store(open.id, moveItem(blocks, index, 1))}
                    >
                      Down
                    </button>
                    <button
                      className="learn-btn"
                      type="button"
                      aria-label={`Remove activity ${index + 1}`}
                      disabled={!editable || busy}
                      onClick={() => void store(open.id, blocks.filter((item) => item.id !== block.id))}
                    >
                      Remove
                    </button>
                  </div>
                </div>
                <label>
                  <span className="parent-review-caption">Words</span>
                  <textarea
                    value={activityText(block.type, block.data)}
                    disabled={!editable || busy}
                    rows={3}
                    onChange={(event) => queueText(open.id, index, event.target.value)}
                  />
                </label>
              </li>
            ))}
          </ol>
          <div className="parent-review-add">
            <label>
              <span className="parent-review-caption">Add an activity</span>
              <select
                aria-label="Activity to add"
                value={addTypes.includes(addType) ? addType : addTypes[0] || ""}
                disabled={!editable || busy || blocks.length >= ACTIVITY_CAP}
                onChange={(event) => setAddType(event.target.value)}
              >
                {addTypes.map((type) => (
                  <option key={type} value={type}>
                    {activityName(type)}
                  </option>
                ))}
              </select>
            </label>
            <button
              className="learn-btn"
              type="button"
              disabled={!editable || busy || blocks.length >= ACTIVITY_CAP || addTypes.length === 0}
              onClick={() => {
                const type = addTypes.includes(addType) ? addType : addTypes[0];
                if (!type) return;
                void store(open.id, [...blocks, blankActivity(type, `blk_${blocks.length + 1}_${type}`)]);
              }}
            >
              Add
            </button>
          </div>
          {blocks.length >= ACTIVITY_CAP ? <p className="learn-quiet">A lesson can have up to eight activities.</p> : null}

          <section className="parent-review-preview" aria-label="As a child sees it">
            <h3>As a child sees it</h3>
            <p className="learn-quiet">A read-only look at the words, in order. This does not start the lesson.</p>
            {blocks.length === 0 ? <p>This lesson has no activities yet.</p> : null}
            <ol>
              {blocks.map((block, index) => (
                <li key={`preview-${block.id || index}`}>
                  <strong>{activityName(block.type)}</strong>
                  {childLines(block.type, block.data).map((line, lineIndex) => (
                    <p key={`${index}-${lineIndex}`}>{line}</p>
                  ))}
                </li>
              ))}
            </ol>
          </section>
        </section>
      ) : null}

      {open ? (
        <section className="parent-review-refine" aria-label="Refine with AI">
          <h2>Refine with AI</h2>
          <fieldset className="parent-review-scope">
            <legend>Which lessons</legend>
            <label>
              <input
                type="radio"
                name="refine-scope"
                value="lesson"
                checked={refineScope === "lesson"}
                onChange={() => setRefineScope("lesson")}
              />
              This lesson
            </label>
            <label>
              <input
                type="radio"
                name="refine-scope"
                value="course"
                checked={refineScope === "course"}
                onChange={() => setRefineScope("course")}
              />
              Every lesson
            </label>
          </fieldset>
          <div className="parent-review-shortcuts">
            {REFINE_SHORTCUTS.map((shortcut) => (
              <button key={shortcut.id} className="learn-btn" type="button" onClick={() => setRefineText(shortcut.text)}>
                {shortcut.label}
              </button>
            ))}
          </div>
          <label>
            <span className="parent-review-caption">What should change</span>
            <textarea
              aria-label="What should change"
              value={refineText}
              rows={3}
              disabled={!editable || refining}
              onChange={(event) => setRefineText(event.target.value)}
            />
          </label>
          <button className="learn-btn primary" type="button" disabled={!editable || refining || !refineText.trim()} onClick={() => void propose()}>
            Show what would change
          </button>
          {refining && proposal ? <p className="learn-quiet">Rewriting {chosen.length} lessons.</p> : null}
          {refineError ? (
            <div className="banner" role="alert" ref={refineAlert}>
              <p>{refineError}</p>
            </div>
          ) : null}
          {proposal ? (
            <div className="parent-review-proposal">
              {proposal.summary ? <p>{proposal.summary}</p> : null}
              <ul>
                {proposal.lessons.map((lesson) => (
                  <li key={lesson.id}>
                    <label>
                      <input
                        type="checkbox"
                        checked={ticks[lesson.id] !== false}
                        onChange={(event) => setTicks((current) => ({ ...current, [lesson.id]: event.target.checked }))}
                      />
                      <span>
                        {lesson.title}: {lesson.change || "This lesson would change."}
                      </span>
                    </label>
                    {lesson.blocks ? (
                      <p className="learn-quiet">
                        New activities: {lesson.blocks.map((block) => activityName(block.type)).join(", ")}
                      </p>
                    ) : (
                      <p className="learn-quiet">Written in full when you apply.</p>
                    )}
                  </li>
                ))}
              </ul>
              {heldTypes.map((type) => (
                <button key={type} className="learn-btn" type="button" onClick={() => void allow(type)}>
                  Switch on {activityName(type)}
                </button>
              ))}
              <div className="parent-describe-actions">
                <button className="learn-btn primary" type="button" disabled={refining || chosen.length === 0 || heldTypes.length > 0} onClick={() => void applyProposal()}>
                  Apply
                </button>
                <button
                  className="learn-btn"
                  type="button"
                  disabled={refining}
                  onClick={() => {
                    setProposal(null);
                    setRefineError("");
                  }}
                >
                  Decline
                </button>
              </div>
            </div>
          ) : null}
        </section>
      ) : null}

      <div className="parent-describe-actions">
        <button className="learn-btn" type="button" onClick={onBack}>
          ← Back
        </button>
      </div>
    </div>
  );
}
