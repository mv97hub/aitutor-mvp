"use client";

import { useEffect, useRef, useState } from "react";

import { api } from "@/lib/api";
import type { KcPipeline } from "@/lib/kc";
import { PipelineStageError, runPipeline, stageRunner } from "@/lib/kc-pipeline";
import { parentModelFailure, providerErrorKind } from "@/lib/kc-stage";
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

type Slot = {
  pipeline: (value: KcPipeline) => void;
  writing: (unit: number | null, review: boolean, pushing: boolean) => void;
  fail: (unit: number | null, check: boolean, message: string) => void;
  note: (text: string) => void;
  idle: () => void;
};

const slots = new Map<string, Slot>();
const runs = new Map<string, Promise<void>>();
const paused = new Set<string>();

function snapshotOf(pipeline: KcPipeline | null): BuildSnapshot {
  const lessonsTotal = (pipeline?.blueprint?.units ?? []).reduce((total, unit) => total + unit.components.length, 0);
  return {
    unitsDone: pipeline?.units_done ?? 0,
    unitsTotal: pipeline?.units_total ?? 0,
    checked: Boolean(pipeline?.review),
    pushed: Boolean(pipeline?.pushed),
    lessonsDone: 0,
    lessonsTotal,
    finalCheck: false,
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

export function ParentBuild({
  courseId,
  model,
  editable,
  onBack,
  beginModelWork,
  endModelWork,
}: {
  courseId: string;
  model: string | null;
  editable: boolean;
  onBack: () => void;
  beginModelWork: () => Promise<void>;
  endModelWork: () => void;
}) {
  const [pipeline, setPipeline] = useState<KcPipeline | null>(null);
  const [writingUnit, setWritingUnit] = useState<number | null>(null);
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

  function show(next: KcPipeline) {
    setPipeline(next);
    setBar((current) => buildProgress(current, snapshotOf(next)));
    if (startedAt.current) {
      const gained = next.units_done - startedDone.current;
      setLeft(minutesLeft(gained, Date.now() - startedAt.current, Math.max(0, next.units_total - next.units_done)));
    }
  }

  useEffect(() => {
    const slot: Slot = {
      pipeline: (next) => show(next),
      writing: (unit, review, push) => {
        setWritingUnit(unit);
        setChecking(review);
        setPushing(push);
        setRunning(true);
        setFailedUnit(null);
        setFailedCheck(false);
        setError("");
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
      note: (text) => setNote(text),
      idle: () => {
        setWritingUnit(null);
        setChecking(false);
        setPushing(false);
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

  async function continueBuild() {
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
        const fresh = await api<KcPipeline>(`/kc/courses/${courseId}/pipeline`);
        slots.get(courseId)?.pipeline(fresh);
      }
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

  function retry() {
    setError("");
    setFailedUnit(null);
    setFailedCheck(false);
    paused.delete(courseId);
    const job = continueBuild();
    runs.set(courseId, job);
    void job.finally(() => {
      if (runs.get(courseId) === job) runs.delete(courseId);
    });
  }

  const snap = snapshotOf(pipeline);
  const pieces = buildPieceCount(snap);
  const percent = buildPercent(bar);
  const lessons = lessonsOf(pipeline);
  const descriptionsDone = snap.unitsTotal > 0 && snap.unitsDone >= snap.unitsTotal;
  const partOneDone = descriptionsDone && snap.checked && snap.pushed;
  const waitingOnOutline = pipeline != null && !pipeline.approved;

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
            <strong>Not started</strong>
          </li>
          <li>
            <span>Final check</span>
            <small>Every lesson complete and ready for a child</small>
            <strong>Not started</strong>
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
          ? checking
            ? "Checking the course."
            : pushing
              ? "Adding the lessons."
              : writingUnit != null
                ? `Writing unit ${writingUnit + 1}.`
                : "Working."
          : partOneDone
            ? "Lesson descriptions are saved. Lesson activities come next."
            : ""}
      </div>

      {waitingOnOutline ? <p>Finish the outline before the lessons are written.</p> : null}

      {lessons.length > 0 ? (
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
        {error ? (
          <button className="learn-btn primary" type="button" onClick={retry}>
            Try again
          </button>
        ) : null}
      </div>
    </div>
  );
}
