"use client";

import { useEffect, useRef, useState } from "react";

import { api } from "@/lib/api";
import type { KcPipeline } from "@/lib/kc";
import { anotherModel } from "@/lib/parent-activities";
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

type ParentBuildRun = {
  status: string;
  model: string;
  note: string;
  step: string;
  unit: number | null;
  writing: string[];
  finished: string[];
  pending: { id: string; code: string; title: string }[];
  failed_unit: number | null;
  failed_check: boolean;
};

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

function activityStatus(lesson: BuildLesson, writingIds: string[], running: boolean): LessonBuildStatus {
  if (writingIds.includes(lesson.id)) return "Writing";
  if (lesson.written) return "Ready";
  if (running) return "Running";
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

  function applyRun(run: ParentBuildRun) {
    const active = run.status === "running";
    setRunning(active);
    setWritingIds(active ? run.writing : []);
    setChecking(active && run.step === "review");
    setPushing(active && run.step === "push");
    setWritingUnit(active && run.step === "unit" && run.unit != null ? run.unit : null);
    setHeld(run.status === "stopped" && !run.note);
    setFailedUnit(run.status === "stopped" ? run.failed_unit : null);
    if (run.note) setError(run.note);
    else if (active || run.status === "done" || run.status === "idle") setError("");
  }

  async function kick(chosen: string) {
    setError("");
    setNote("");
    holdModelSave(courseId);
    await beginModelWork();
    if (!startedAt.current) {
      startedAt.current = Date.now();
      startedDone.current = pipelineRef.current?.units_done ?? 0;
    }
    let response: Response;
    try {
      response = await fetch("/api/kc/course-draft", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action: "server-build", course_id: courseId, model: chosen }),
      });
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "The build could not start.");
      setRunning(false);
      releaseModelSave(courseId);
      endModelWork();
      return;
    }
    if (!response.ok) {
      const body = (await response.json().catch(() => ({}))) as { error?: unknown };
      setError(typeof body.error === "string" ? body.error : "The build could not start.");
      setRunning(false);
      releaseModelSave(courseId);
      endModelWork();
      return;
    }
    setHeld(false);
    setRunning(true);
  }

  async function pause() {
    try {
      await api(`/kc/courses/${courseId}/parent-build/stop`, {
        method: "POST",
        body: JSON.stringify({ note: "" }),
      });
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "The build could not be paused.");
      return;
    }
    setHeld(true);
    setRunning(false);
    setWritingIds([]);
    setChecking(false);
    setPushing(false);
    setWritingUnit(null);
  }

  function retry(activityModel: string | null = model) {
    if (!activityModel) return;
    setFailedUnit(null);
    void kick(activityModel);
  }

  useEffect(() => {
    let live = true;
    void (async () => {
      try {
        const loaded = await api<KcPipeline>(`/kc/courses/${courseId}/pipeline`);
        if (!live) return;
        show(loaded);
        let built: BuildState | null = null;
        try {
          built = await api<BuildState>(`/kc/courses/${courseId}/build`);
          if (live) showBuild(built);
        } catch {
          /* The lesson list still comes from the outline until the build state loads. */
        }
        if (!live) return;
        if (!model) {
          setNote("Writing stays off until a model is set up. Finished units stay saved.");
          return;
        }
        if (!editable || !loaded.approved) return;
        const run = await api<ParentBuildRun>(`/kc/courses/${courseId}/parent-build`);
        if (!live) return;
        applyRun(run);
        if (run.status === "stopped" || run.status === "done") return;
        const unfinished = built?.lessons.some((lesson) => !lesson.written) ?? false;
        const hasWork =
          run.status === "running" ||
          loaded.next?.stage === "unit" ||
          loaded.next?.stage === "review" ||
          (loaded.stage === "draft" && Boolean(loaded.draft) && !loaded.pushed) ||
          unfinished;
        if (!hasWork) return;
        await kick(model);
      } catch (err: unknown) {
        if (live) setError(err instanceof Error ? err.message : "The build could not be opened.");
      }
    })();
    return () => {
      live = false;
    };
    // The saved build is loaded once per course. The server keeps going after this page closes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [courseId, editable, model]);

  useEffect(() => {
    if (!running) return;
    let live = true;
    let timer = 0;
    async function tick() {
      try {
        const [loaded, built, run] = await Promise.all([
          api<KcPipeline>(`/kc/courses/${courseId}/pipeline`),
          api<BuildState>(`/kc/courses/${courseId}/build`),
          api<ParentBuildRun>(`/kc/courses/${courseId}/parent-build`),
        ]);
        if (!live) return;
        show(loaded);
        showBuild(built);
        applyRun(run);
        if (!startedAt.current) {
          startedAt.current = Date.now();
          startedDone.current = loaded.units_done;
        }
        if (run.status === "running") {
          timer = window.setTimeout(() => void tick(), 2000);
          return;
        }
        releaseModelSave(courseId);
        endModelWork();
      } catch {
        if (!live) return;
        timer = window.setTimeout(() => void tick(), 2000);
      }
    }
    timer = window.setTimeout(() => void tick(), 400);
    return () => {
      live = false;
      window.clearTimeout(timer);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [running, courseId]);

  useEffect(() => {
    return () => {
      releaseModelSave(courseId);
      endModelWork();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [courseId]);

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
  const writingNow = writingIds.length > 0 || writingUnit != null;
  const runLabel = running ? (writingNow ? "Writing" : "Running") : "";

  return (
    <div className="parent-build">
      <div className="parent-build-panel">
        <div className="parent-build-heading">
          <p>Building your course</p>
          <p>{left ? `Step 4 of 5 · ${left}` : "Step 4 of 5"}</p>
        </div>
        <div className="parent-build-meter">
          <p className="parent-build-percent">{percent}%</p>
          {runLabel ? (
            <p className="parent-build-state" role="status">
              {runLabel}
            </p>
          ) : null}
        </div>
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
            <strong>{checking ? "Checking" : snap.checked ? "6 of 6 checks" : "Not started"}</strong>
          </li>
          <li>
            <span>Lessons added to the course</span>
            <small>A saved lesson for every title in the outline</small>
            <strong>{pushing ? "Adding" : snap.pushed ? `${snap.lessonsTotal} lessons` : "Not started"}</strong>
          </li>
          <li>
            <span>Lesson goals</span>
            <small>Outcomes, key items, and Basic, Deeper, and Expert lines for each lesson</small>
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
            <strong>{snap.finalCheck ? "Done" : running && heldBack ? runLabel : "Not started"}</strong>
          </li>
        </ul>
      </div>

      {note ? <p className="learn-quiet">{note}</p> : null}
      {error ? (
        <div className="banner" role="alert">
          <p>{error}</p>
        </div>
      ) : null}
      <div role={running ? undefined : "status"} className="learn-quiet">
        {running
          ? writingIds.length
            ? `Writing ${writingIds.length === 1 ? "1 lesson" : `${writingIds.length} lessons`}.`
            : checking
              ? "Checking the course."
              : pushing
                ? "Adding the lessons."
                : writingUnit != null
                  ? `Writing unit ${writingUnit + 1}.`
                  : "Running."
          : snap.finalCheck
            ? "The lessons are ready to review."
            : partOneDone
              ? "Lesson descriptions are saved. Lesson goals come next."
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
                <strong>{activityStatus(lesson, writingIds, running)}</strong>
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
                running,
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
          <button className="learn-btn" type="button" onClick={() => void pause()}>
            Pause
          </button>
        ) : null}
        {held && !running ? (
          <button className="learn-btn primary" type="button" onClick={() => retry()}>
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
