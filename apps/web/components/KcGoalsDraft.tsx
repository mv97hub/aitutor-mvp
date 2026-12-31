"use client";

import { useEffect, useState } from "react";

import { api } from "@/lib/api";
import type { KcCourse } from "@/lib/kc";
import { draftGoalsLessons, writeGoalsLesson, type GoalsDraftLesson } from "@/lib/kc-goals-draft";
import { studioHref, type CreatorSurface } from "@/lib/kc-creator-surface";
import { kcModel } from "@/lib/kc-models";

type DraftState = {
  lessons: GoalsDraftLesson[];
};

export function KcGoalsDraft({
  course,
  model,
  nodeId = null,
  autoStart = false,
  surface = "desktop",
  scope = "both",
}: {
  course: KcCourse;
  model: string;
  nodeId?: string | null;
  autoStart?: boolean;
  surface?: CreatorSurface;
  scope?: "both" | "all" | "lesson";
}) {
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [pendingNode, setPendingNode] = useState<string | null>(null);
  const [started, setStarted] = useState(false);

  useEffect(() => {
    if (!autoStart || started) return;
    if (course.lesson_format !== "items" || !course.components.length) return;
    setStarted(true);
    void run(null, false);
    // The first push starts one draft. Later reruns use the buttons.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [autoStart, course.id]);

  async function loadLessons(): Promise<GoalsDraftLesson[]> {
    const state = await api<DraftState>(`/kc/courses/${course.id}/goals-draft`);
    return state.lessons ?? [];
  }

  async function run(target: string | null, confirm: boolean) {
    setBusy(true);
    setError(null);
    setNote("Writing lesson goals…");
    try {
      const lessons = await loadLessons();
      const chosen = target ? lessons.filter((lesson) => lesson.id === target) : lessons;
      if (!confirm && chosen.some((lesson) => lesson.hand_edited)) {
        setPendingNode(target);
        setConfirmOpen(true);
        setNote("");
        return;
      }
      const result = await draftGoalsLessons(
        lessons,
        {
          writeLesson: (lesson) => writeGoalsLesson(course.id, lesson.id, kcModel(model)),
          checkLesson: async (lesson) => {
            const checked = await api<{ problems: string[] }>(`/kc/nodes/${lesson.id}/goals-check`);
            return checked.problems ?? [];
          },
        },
        { nodeId: target, confirm },
      );
      const failed = result.failed.map((item) => item.lesson.title);
      const skipped = result.skipped.map((lesson) => lesson.title);
      const parts = [
        result.written.length ? `Wrote ${result.written.length} lesson${result.written.length === 1 ? "" : "s"}.` : "",
        skipped.length ? `Left ${skipped.join(", ")} as edited.` : "",
        failed.length ? `Still failing: ${failed.join(", ")}.` : "",
      ].filter(Boolean);
      setNote(parts.join(" ") || "No lesson needed writing.");
      if (failed.length) {
        setError(result.failed.map((item) => `${item.lesson.title}: ${item.problems[0] || "still failing"}`).join(" "));
        return;
      }
      window.location.assign(studioHref(surface, { course: course.id, kc: target ?? undefined }));
    } catch (err) {
      setError(err instanceof Error ? err.message : "The lesson goals could not be written.");
      setNote("");
    } finally {
      setBusy(false);
    }
  }

  if (course.lesson_format !== "items" || !course.components.length) return null;

  return (
    <section className="kc-goals-draft" aria-label="Write lesson goals">
      <h2>Write lesson goals</h2>
      <p className="ds-quiet">
        After the outline is pushed, this writes each lesson&apos;s big question, outcomes in the learner&apos;s words, key
        items, the grading line, and the Basic, Deeper, and Expert lines. The finish depth comes from the audience.
      </p>
      {error ? (
        <div className="banner" role="alert">
          <p>{error}</p>
        </div>
      ) : null}
      {note ? (
        <p className="ds-quiet" role="status">
          {note}
        </p>
      ) : null}
      <div className="kc-pipeline-actions">
        {scope !== "lesson" ? (
          <button className="button" type="button" disabled={busy} onClick={() => void run(null, false)}>
            Write every lesson
          </button>
        ) : null}
        {nodeId && scope !== "all" ? (
          <button className="ghost" type="button" disabled={busy} onClick={() => void run(nodeId, false)}>
            Write this lesson
          </button>
        ) : null}
      </div>
      {confirmOpen ? (
        <div className="kc-confirm" role="dialog" aria-modal="true" aria-label="Overwrite edited lessons">
          <p>A lesson you edited by hand will be overwritten. Continue?</p>
          <div className="kc-pipeline-actions">
            <button
              className="button"
              type="button"
              disabled={busy}
              onClick={() => {
                setConfirmOpen(false);
                void run(pendingNode, true);
              }}
            >
              Overwrite edited lessons
            </button>
            <button
              className="ghost"
              type="button"
              onClick={() => {
                setConfirmOpen(false);
                void run(pendingNode, false);
              }}
            >
              Keep my edits
            </button>
          </div>
        </div>
      ) : null}
    </section>
  );
}
