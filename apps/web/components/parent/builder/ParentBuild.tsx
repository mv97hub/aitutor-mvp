"use client";

import { useEffect, useRef, useState } from "react";

import { api } from "@/lib/api";
import type { KcPipeline } from "@/lib/kc";
import { PipelineStageError, runPipeline, stageRunner } from "@/lib/kc-pipeline";
import { parentModelFailure, providerErrorKind } from "@/lib/kc-stage";
import { anotherModel, writeLessons } from "@/lib/parent-activities";
import { holdModelSave, releaseModelSave } from "@/lib/parent-describe";
import {
  buildPercent,
  buildPieceCount,
  buildProgress,
  lessonDescriptionStatus,
  minutesLeft,
  type BuildSnapshot,
  type LessonBuildStatus,
} from "@/lib/parent-build";

type BuildLesson = {
  id: string;
  code: string;
  title: string;
  written: boolean;
  placeholder: boolean;
  stock_passage: boolean;
};

type BuildState = {
  lessons: BuildLesson[];
  lessons_done: number;
  lessons_total: number;
  final_check: boolean;
  failed: { code: string; title: string; reasons: string[] }[];
};

type Slot = {
  pipeline: (value: KcPipeline) => void;
  build: (value: BuildState) => void;
  writing: (unit: number | null, review: boolean, pushing: boolean) => void;
  writingLesson: (id: string, on: boolean) => void;
  fail: (unit: number | null, check: boolean, message: string) => void;
  lessonProblem: (message: string) => void;
  note: (text: string) => void;
  idle: () => void;
};

const slots = new Map<string, Slot>();
const runs = new Map<string, Promise<void>>();
const paused = new Set<string>();

function snapshotOf(pipeline: KcPipeline | null, activities: BuildState | null): BuildSnapshot {
  const blueprintTotal = (pipeline?.blueprint?.units ?? []).reduce((total, unit) => total + unit.components.length, 0);
  const lessonsTotal = activities && activities.lessons_total > 0 ? activities.lessons_total : blueprintTotal;
  return {
    unitsDone: pipeline?.units_done ?? 0,
    unitsTotal: pipeline?.units_total ?? 0,
    checked: Boolean(pipeline?.review),
    pushed: Boolean(pipeline?.pushed),
    lessonsDone: activities?.lessons_done ?? 0,
    lessonsTotal,
    finalCheck: activities?.final_check ?? false,
  };
}

function lessonsOf(pipeline: KcPipeline | null): { key: string; title: string; unitIndex: number }[] {
  const rows: { key: string; title: string; unitIndex: number }[] = [];
  (pipeline?.blueprint?.units ?? []).forEach((unit, unitIndex) => {
    unit.components.forEach((item, index) => {
      rows.push({ key: item.code || `${unitIndex}-${index}`, title: item.title || "Lesson", unitIndex });
    });
  });
  return rows;
}

function activityStatus(lesson: BuildLesson, writingIds: string[]): LessonBuildStatus {
  if (writingIds.includes(lesson.id)) return "Writing";
  if (lesson.written) return "Ready";
  if (lesson.placeholder || lesson.stock_passage) return "Needs another try";
  return "Waiting";
}

export function ParentBuild({
  courseId,
  model,
  models,
  editable,
  onBack,
  beginModelWork,
  endModelWork,
  onReview,
}: {
  courseId: string;
  model: string | null;
  models: string[];
  editable: boolean;
  onBack: () => void;
  beginModelWork: () => Promise<void>;
  endModelWork: () => void;
  onReview?: () => void;
}) {
  const [pipeline, setPipeline] = useState<KcPipeline | null>(null);
  const [activities, setActivities] = useState<BuildState | null>(null);
  const [writingUnit, setWritingUnit] = useState<number | null>(null);
  const [writingIds, setWritingIds] = useState<string[]>([]);
  const [checking, setChecking] = useState(false);
  const [pushing, setPushing] = useState(false);
  const [failedUnit, setFailedUnit] = useState<number | null>(null);
  const [failedCheck, setFailedCheck] = useState(false);
  const [error, setError] = useState("");
  const [note, setNote] = useState("");
  const [running, setRunning] = useState(false);
  const [held, setHeld] = useState(false);
  const [bar, setBar] = useState(0);
  const [left, setLeft] = useState("");
  const startedAt = useRef(0);
  const startedDone = useRef(0);
  const pipelineRef = useRef<KcPipeline | null>(null);
  const activitiesRef = useRef<BuildState | null>(null);

  function show(next: KcPipeline) {
    pipelineRef.current = next;
    setPipeline(next);
    setBar((current) => buildProgress(current, snapshotOf(next, activitiesRef.current)));
    if (startedAt.current) {
      const gained = next.units_done - startedDone.current;
      setLeft(minutesLeft(gained, Date.now() - startedAt.current, Math.max(0, next.units_total - next.units_done)));
    }
  }

  function showBuild(next: BuildState) {
    activitiesRef.current = next;
    setActivities(next);
    setBar((current) => buildProgress(current, snapshotOf(pipelineRef.current, next)));
  }

  useEffect(() => {
    const slot: Slot = {
      pipeline: (next) => show(next),
      build: (next) => showBuild(next),
      writing: (unit, review, push) => {
        setWritingUnit(unit);
        setChecking(review);
        setPushing(push);
        setRunning(true);
        setFailedUnit(null);
        setFailedCheck(false);
        setError("");
      },
      writingLesson: (id, on) => {
        setWritingIds((current) => (on ? [...current, id] : current.filter((item) => item !== id)));
        setRunning(true);
      },
      fail: (unit, check, message) => {
        setWritingUnit(null);
        setChecking(false);
        setPushing(false);
        setRunning(false);
        setFailedUnit(unit);
        setFailedCheck(check);
        setError(message);
      },
      lessonProblem: (message) => setError(message),
      note: (text) => setNote(text),
      idle: () => {
        setWritingUnit(null);
        setChecking(false);
        setPushing(false);
        setWritingIds([]);
        setRunning(false);
      },
    };
    slots.set(courseId, slot);
    return () => {
      if (slots.get(courseId) === slot) slots.delete(courseId);
    };
  });

  useEffect(() => {
    let live = true;
    void api<KcPipeline>(`/kc/courses/${courseId}/pipeline`)
      .then((loaded) => {
        if (live) show(loaded);
      })
      .catch((err: unknown) => {
        if (live) setError(err instanceof Error ? err.message : "The build could not be opened.");
      });
    void api<BuildState>(`/kc/courses/${courseId}/build`)
      .then((loaded) => {
        if (live) showBuild(loaded);
      })
      .catch(() => {
        /* The lesson list still comes from the outline until the build state loads. */
      });
    return () => {
      live = false;
    };
    // Load the saved build once.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [courseId]);

  useEffect(() => {
    if (!editable) return;
    const existing = runs.get(courseId);
    const job = existing ?? continueBuild();
    if (!existing) runs.set(courseId, job);
    void job.finally(() => {
      if (runs.get(courseId) === job) runs.delete(courseId);
    });
    // Continue from the last saved unit when the step opens.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [courseId, editable]);

  async function refreshBuild() {
    const state = await api<BuildState>(`/kc/courses/${courseId}/build`);
    slots.get(courseId)?.build(state);
    return state;
  }

  async function writeOne(lesson: BuildLesson, chosen: string) {
    if (paused.has(courseId)) return;
    slots.get(courseId)?.writingLesson(lesson.id, true);
    try {
      const response = await fetch("/api/kc/course-draft", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          action: "lesson",
          course_id: courseId,
          node_id: lesson.id,
          model: chosen,
        }),
      });
      const body = (await response.json()) as { error?: string };
      if (!response.ok || body.error) {
        throw new Error(body.error || "This lesson could not be written.");
      }
    } catch (err) {
      const message = parentModelFailure(providerErrorKind(err), err);
      slots.get(courseId)?.lessonProblem(message);
      throw new Error(message);
    } finally {
      slots.get(courseId)?.writingLesson(lesson.id, false);
      try {
        await refreshBuild();
      } catch {
        /* The failure sentence is already on the page. */
      }
    }
  }

  async function writePending(chosen: string, only?: string[]) {
    if (paused.has(courseId)) return;
    const state = await refreshBuild();
    if (!chosen) {
      slots.get(courseId)?.note("Writing stays off until a model is set up. Finished units stay saved.");
      return;
    }
    let pending = state.lessons.filter((lesson) => !lesson.written);
    if (only) {
      const wanted = new Set(only);
      pending = pending.filter((lesson) => wanted.has(lesson.id));
    }
    if (!pending.length) return;
    const result = await writeLessons(pending, (lesson) => writeOne(lesson, chosen), 2, () => paused.has(courseId));
    if (result.failed.length) {
      const reason = result.failed[0]?.error;
      slots.get(courseId)?.lessonProblem(parentModelFailure(providerErrorKind(reason), reason));
    }
  }

  async function continueBuild(activityModel: string | null = model) {
    if (paused.has(courseId)) return;
    holdModelSave(courseId);
    setRunning(true);
    try {
      await beginModelWork();
      let current = await api<KcPipeline>(`/kc/courses/${courseId}/pipeline`);
      slots.get(courseId)?.pipeline(current);
      if (!startedAt.current) {
        startedAt.current = Date.now();
        startedDone.current = current.units_done;
      }
      const needsStage = current.next?.stage === "unit" || current.next?.stage === "review";
      if (needsStage && !model) {
        slots.get(courseId)?.note("Writing stays off until a model is set up. Finished units stay saved.");
        return;
      }
      if (needsStage && model && current.approved) {
        const chosen = model;
        const runner = stageRunner(courseId, chosen, () => current.units_total);
        current = await runPipeline(
          current,
          async (request, onEvent) => {
            if (request.stage !== "unit" && request.stage !== "review") {
              throw new PipelineStageError("The outline is not ready to build.", request);
            }
            slots.get(courseId)?.writing(request.stage === "unit" ? request.unit : null, request.stage === "review", false);
            const next = await runner(request, onEvent);
            slots.get(courseId)?.pipeline(next);
            return next;
          },
          (next) => slots.get(courseId)?.pipeline(next),
          () => {},
          () => paused.has(courseId),
        );
      }
      if (paused.has(courseId)) return;
      if (current.stage === "draft" && current.draft && !current.pushed) {
        slots.get(courseId)?.writing(null, false, true);
        await api(`/kc/courses/${courseId}/push`, {
          method: "POST",
          body: JSON.stringify({ components: current.draft.components }),
        });
        current = await api<KcPipeline>(`/kc/courses/${courseId}/pipeline`);
        slots.get(courseId)?.pipeline(current);
      }
      if (paused.has(courseId)) return;
      if (current.pushed) await writePending(activityModel ?? "");
    } catch (err) {
      const request = err instanceof PipelineStageError ? err.request : null;
      const message = parentModelFailure(providerErrorKind(err), err);
      slots.get(courseId)?.fail(request?.stage === "unit" ? request.unit : null, request?.stage === "review", message);
    } finally {
      slots.get(courseId)?.idle();
      releaseModelSave(courseId);
      endModelWork();
    }
  }

  function retry(activityModel: string | null = model) {
    setError("");
    setFailedUnit(null);
    setFailedCheck(false);
    paused.delete(courseId);
    const job = continueBuild(activityModel);
    runs.set(courseId, job);
    void job.finally(() => {
      if (runs.get(courseId) === job) runs.delete(courseId);
    });
  }

  const snap = snapshotOf(pipeline, activities);
  const pieces = buildPieceCount(snap);
  const percent = buildPercent(bar);
  const lessons = lessonsOf(pipeline);
  const descriptionsDone = snap.unitsTotal > 0 && snap.unitsDone >= snap.unitsTotal;
  const partOneDone = descriptionsDone && snap.checked && snap.pushed;
  const waitingOnOutline = pipeline != null && !pipeline.approved;
  const openLessons = activities?.lessons.filter((lesson) => !lesson.written) ?? [];
  const otherModel = model ? anotherModel(model, models) : null;
  const heldBack = Boolean(activities?.failed.length);

  return (
    <div className="parent-build">
      <div className="parent-build-panel">
        <div className="parent-build-heading">
          <p>Building your course</p>
          <p>{left ? `Step 4 of 5 · ${left}` : "Step 4 of 5"}</p>
        </div>
        <p className="parent-build-percent">{percent}%</p>
        <progress
          className="parent-build-bar"
          value={pieces.total === 0 ? 0 : bar * pieces.total}
          max={pieces.total || 1}
          aria-valuetext={`${percent}%`}
        />
        <ul className="parent-build-rows">
          <li>
            <span>Lesson descriptions</span>
            <small>What each lesson teaches</small>
            <strong>{snap.unitsTotal === 0 ? "Not started" : `${Math.min(snap.unitsDone, snap.unitsTotal)} of ${snap.unitsTotal} units`}</strong>
          </li>
          <li>
            <span>Course check</span>
            <small>Gaps, overlap, jumps, capstone, outcomes, reading level</small>
            <strong>{checking ? "Checking" : failedCheck ? "Needs another try" : snap.checked ? "6 of 6 checks" : "Not started"}</strong>
          </li>
          <li>
            <span>Lessons added to the course</span>
            <small>A saved lesson for every title in the outline</small>
            <strong>{pushing ? "Adding" : snap.pushed ? `${snap.lessonsTotal} lessons` : "Not started"}</strong>
          </li>
          <li>
            <span>Lesson activities</span>
            <small>Explanations, questions, and checks for each lesson</small>
            <strong>
              {writingIds.length
                ? "Writing"
                : snap.pushed
                  ? `${snap.lessonsDone} of ${snap.lessonsTotal} lessons`
                  : "Not started"}
            </strong>
          </li>
          <li>
            <span>Final check</span>
            <small>Every lesson complete and ready for a child</small>
            <strong>{snap.finalCheck ? "Done" : heldBack ? "Needs another try" : "Not started"}</strong>
          </li>
        </ul>
      </div>

      {note ? <p className="learn-quiet">{note}</p> : null}
      {error ? (
        <div className="banner" role="alert">
          <p>{error}</p>
        </div>
      ) : null}
      <div role="status" className="learn-quiet">
        {running
          ? writingIds.length
            ? `Writing ${writingIds.length === 1 ? "1 lesson" : `${writingIds.length} lessons`}.`
            : checking
              ? "Checking the course."
              : pushing
                ? "Adding the lessons."
                : writingUnit != null
                  ? `Writing unit ${writingUnit + 1}.`
                  : "Working."
          : snap.finalCheck
            ? "The lessons are ready to review."
            : partOneDone
              ? "Lesson descriptions are saved. Lesson activities come next."
              : ""}
      </div>

      {waitingOnOutline ? <p>Finish the outline before the lessons are written.</p> : null}

      {snap.pushed && activities && activities.lessons.length > 0 ? (
        <div>
          <div className="parent-build-lesson-head">
            <h2>Lessons</h2>
          </div>
          <ol className="parent-build-lessons">
            {activities.lessons.map((lesson, index) => (
              <li key={lesson.id}>
                <span>
                  {index + 1}. {lesson.title || "Lesson"}
                </span>
                <strong>{activityStatus(lesson, writingIds)}</strong>
              </li>
            ))}
          </ol>
        </div>
      ) : lessons.length > 0 ? (
        <div>
          <div className="parent-build-lesson-head">
            <h2>Lessons</h2>
          </div>
          <ol className="parent-build-lessons">
            {lessons.map((lesson, index) => {
              const status: LessonBuildStatus = lessonDescriptionStatus(
                lesson.unitIndex,
                snap.unitsDone,
                writingUnit,
                failedUnit,
              );
              return (
                <li key={lesson.key}>
                  <span>
                    {index + 1}. {lesson.title}
                  </span>
                  <strong>{status}</strong>
                </li>
              );
            })}
          </ol>
        </div>
      ) : null}

      <div className="parent-describe-actions">
        <button className="learn-btn" type="button" onClick={onBack}>
          ← Back
        </button>
        {running ? (
          <button
            className="learn-btn"
            type="button"
            onClick={() => {
              paused.add(courseId);
              setHeld(true);
            }}
          >
            Pause
          </button>
        ) : null}
        {held && !running ? (
          <button className="learn-btn primary" type="button" onClick={() => { setHeld(false); retry(); }}>
            Resume
          </button>
        ) : null}
        {!running && (error || openLessons.length > 0) ? (
          <button className="learn-btn primary" type="button" onClick={() => retry()} disabled={!model && openLessons.length > 0 && !error}>
            Try again
          </button>
        ) : null}
        {!running && openLessons.length > 0 && otherModel ? (
          <button className="learn-btn" type="button" onClick={() => retry(otherModel)}>
            Try with another model
          </button>
        ) : null}
        {!running && snap.pushed && onReview ? (
          <button className="learn-btn primary" type="button" onClick={onReview}>
            Review the lessons
          </button>
        ) : null}
      </div>
    </div>
  );
}
