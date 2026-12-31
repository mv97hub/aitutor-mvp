"use client";

import { useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";

import { KcSurfaceField } from "@/components/KcSurfaceField";
import { api } from "@/lib/api";
import { markKcReady } from "@/lib/kc-actions";
import type { KcCourse } from "@/lib/kc";
import { courseStatus, courseStatusClass } from "@/lib/kc-course-status";
import { studioHref, type CreatorSurface } from "@/lib/kc-creator-surface";
import type { StudioPane, WorkPanel } from "@/lib/kc-studio-layout";

function saveOpen(panel: WorkPanel) {
  if (panel === "lesson") {
    document.getElementById("kc-save-outcomes")?.click();
    return;
  }
  if (panel === "settings") {
    (document.getElementById("kc-course-settings") as HTMLFormElement | null)?.requestSubmit();
    return;
  }
  if (panel === "maps") {
    document.getElementById("kc-save-maps")?.click();
  }
}

export function KcStudioActions({
  course,
  surface,
  panel,
  pane,
  mode,
  selectedLessonId,
  previousId,
  nextId,
  aiOpen,
  onToggleAi,
}: {
  course: KcCourse;
  surface: CreatorSurface;
  panel: WorkPanel;
  pane: StudioPane;
  mode: "wizard" | "chat";
  selectedLessonId: string | null;
  previousId: string | null;
  nextId: string | null;
  aiOpen: boolean;
  onToggleAi: () => void;
}) {
  const router = useRouter();
  const status = courseStatus(course);
  const [dialog, setDialog] = useState<"disable" | "delete" | null>(null);
  const [password, setPassword] = useState("");
  const [dialogError, setDialogError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const stay = {
    course: course.id,
    kc: selectedLessonId,
    panel: panel === "lesson" || panel === "settings" ? undefined : panel,
    mode: mode === "chat" ? "chat" : undefined,
    pane: surface === "mobile" ? pane : undefined,
  };
  const canSave = panel === "settings" || panel === "lesson" || panel === "maps";

  function closeDialog() {
    setDialog(null);
    setDialogError(null);
    setPassword("");
  }

  async function confirmDisable() {
    setBusy(true);
    setDialogError(null);
    try {
      await api(`/kc/courses/${course.id}/disable`, { method: "POST" });
      closeDialog();
      router.refresh();
    } catch (err) {
      setDialogError(err instanceof Error ? err.message : "The course did not disable.");
    } finally {
      setBusy(false);
    }
  }

  async function submitDelete(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setDialogError(null);
    try {
      await api(`/kc/courses/${course.id}/delete`, {
        method: "POST",
        body: JSON.stringify({ password }),
      });
      window.location.assign(studioHref(surface));
    } catch (err) {
      setDialogError(err instanceof Error ? err.message : "The password is wrong.");
      setBusy(false);
    }
  }

  return (
    <header className="kc-work-head">
      <div className="kc-work-title">
        <span className="studio-code">{course.code}</span>
        <h1>{course.title}</h1>
        <span className={courseStatusClass(status)}>{status}</span>
      </div>
      <div className="kc-work-actions">
        {previousId ? (
          <a className="ghost" href={studioHref(surface, { ...stay, kc: previousId, panel: undefined, pane: surface === "mobile" ? "work" : stay.pane })}>
            Previous lesson
          </a>
        ) : null}
        {nextId ? (
          <a className="ghost" href={studioHref(surface, { ...stay, kc: nextId, panel: undefined, pane: surface === "mobile" ? "work" : stay.pane })}>
            Next lesson
          </a>
        ) : null}
        {canSave ? (
          <button className="button" type="button" onClick={() => saveOpen(panel)}>
            Save
          </button>
        ) : null}
        {status !== "Ready" ? (
          <form action={markKcReady}>
            <input type="hidden" name="course_id" value={course.id} />
            <KcSurfaceField surface={surface} />
            {selectedLessonId ? <input type="hidden" name="kc" value={selectedLessonId} /> : null}
            {panel !== "lesson" && panel !== "settings" ? <input type="hidden" name="panel" value={panel} /> : null}
            {mode === "chat" ? <input type="hidden" name="mode" value="chat" /> : null}
            {surface === "mobile" ? <input type="hidden" name="pane" value={pane} /> : null}
            <button type="submit">{status === "Disabled" ? "Enable" : "Mark ready"}</button>
          </form>
        ) : (
          <button
            type="button"
            className="ghost"
            disabled={busy}
            onClick={() => {
              setDialogError(null);
              setDialog("disable");
            }}
          >
            Disable
          </button>
        )}
        <a className="ghost" href={studioHref(surface, { ...stay, network: "1" })}>
          Network
        </a>
        <button
          type="button"
          className="danger"
          disabled={busy}
          onClick={() => {
            setPassword("");
            setDialogError(null);
            setDialog("delete");
          }}
        >
          Delete
        </button>
        {surface === "desktop" ? (
          <button type="button" className="ghost" aria-pressed={aiOpen} onClick={onToggleAi}>
            {aiOpen ? "Hide AI" : "AI"}
          </button>
        ) : null}
      </div>
      {dialog === "disable" ? (
        <div className="prompt-backdrop" role="presentation" onMouseDown={closeDialog}>
          <div
            className="prompt-dialog settings-dialog"
            role="dialog"
            aria-modal="true"
            aria-labelledby="kc-disable-title"
            onMouseDown={(event) => event.stopPropagation()}
          >
            <header>
              <div>
                <h2 id="kc-disable-title">Disable {course.title}</h2>
                <p>Children will no longer see this course.</p>
              </div>
              <button type="button" className="ghost" onClick={closeDialog}>
                Close
              </button>
            </header>
            <div className="prompt-body">
              {dialogError ? (
                <div className="banner" role="alert">
                  <p>{dialogError}</p>
                </div>
              ) : null}
              <div className="rail-actions">
                <button className="button" type="button" disabled={busy} onClick={() => void confirmDisable()}>
                  Disable
                </button>
                <button type="button" className="ghost" onClick={closeDialog}>
                  Cancel
                </button>
              </div>
            </div>
          </div>
        </div>
      ) : null}
      {dialog === "delete" ? (
        <div className="prompt-backdrop" role="presentation" onMouseDown={closeDialog}>
          <div
            className="prompt-dialog settings-dialog"
            role="dialog"
            aria-modal="true"
            aria-labelledby="kc-delete-title"
            onMouseDown={(event) => event.stopPropagation()}
          >
            <header>
              <div>
                <h2 id="kc-delete-title">Delete {course.title}</h2>
                <p>This removes the KC course and its components.</p>
              </div>
              <button type="button" className="ghost" onClick={closeDialog}>
                Close
              </button>
            </header>
            <form className="prompt-body" onSubmit={(event) => void submitDelete(event)}>
              <label>
                Password
                <input
                  type="password"
                  value={password}
                  autoComplete="off"
                  autoFocus
                  onChange={(event) => setPassword(event.target.value)}
                />
              </label>
              {dialogError ? (
                <div className="banner" role="alert">
                  <p>{dialogError}</p>
                </div>
              ) : null}
              <div className="rail-actions">
                <button className="danger" type="submit" disabled={busy}>
                  Delete
                </button>
                <button type="button" className="ghost" onClick={closeDialog}>
                  Cancel
                </button>
              </div>
            </form>
          </div>
        </div>
      ) : null}
    </header>
  );
}
