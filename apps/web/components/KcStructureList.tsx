"use client";

import { useState } from "react";

import { KcSurfaceField } from "@/components/KcSurfaceField";
import { addKcComponent, deleteKcUnit, moveKcComponent, removeKcComponent } from "@/lib/kc-actions";
import type { KcComponent, KcStructure } from "@/lib/kc";
import { studioHref, type CreatorSurface } from "@/lib/kc-creator-surface";
import { pipelineAction } from "@/lib/kc-pipeline";
import { structureControls, unitsAfterStartOver, type StartOverChoice } from "@/lib/kc-structure";
import type { WorkPanel } from "@/lib/kc-studio-layout";

function rowStatus(row: { missing: string[]; marked_complete: boolean }) {
  if (row.missing.length) return row.missing.join(", ");
  if (row.marked_complete) return "Marked complete";
  return "Complete";
}

const PAGES: { id: Exclude<WorkPanel, "lesson">; label: string; panel?: string }[] = [
  { id: "settings", label: "Course settings" },
  { id: "maps", label: "Maps", panel: "maps" },
  { id: "import", label: "Import / Export", panel: "import" },
  { id: "history", label: "History", panel: "history" },
];

/** Units and components. Deleting a unit or a component asks first. */
export function KcStructureList({
  courseId,
  structure,
  patches,
  order,
  mode = "wizard",
  lessonFormat,
  surface = "desktop",
  selectedId = null,
  panel = "settings",
  courseTitle,
  status,
}: {
  courseId: string;
  structure: KcStructure | null;
  patches: KcComponent[];
  order: string[];
  mode?: "wizard" | "chat";
  lessonFormat?: string;
  surface?: CreatorSurface;
  selectedId?: string | null;
  panel?: WorkPanel;
  courseTitle?: string;
  status?: string;
}) {
  const unitGroups = (structure?.groups ?? []).filter((group) => typeof group.unit_index === "number");
  const controls = structureControls(unitGroups.length);
  const [resetOpen, setResetOpen] = useState(false);
  const [resetError, setResetError] = useState<string | null>(null);
  const chat = mode === "chat" ? "chat" : undefined;
  const pane = surface === "mobile" ? "work" : undefined;

  function pageHref(pagePanel?: string) {
    return studioHref(surface, { course: courseId, panel: pagePanel, mode: chat, pane });
  }

  function lessonHref(id: string) {
    return studioHref(surface, { course: courseId, kc: id, mode: chat, pane });
  }

  async function confirmStartOver(choice: StartOverChoice) {
    const remaining = unitsAfterStartOver(unitGroups, choice);
    const clearComponents = choice === "delete-components" && remaining.length === 0;
    setResetOpen(false);
    setResetError(null);
    try {
      await pipelineAction(courseId, "reset", { components: clearComponents });
      window.location.assign(studioHref(surface, { course: courseId, mode: chat, pane }));
    } catch (error) {
      setResetError(error instanceof Error ? error.message : "The draft did not reset.");
    }
  }

  return (
    <div className="kc-structure kc-outline">
      <div className="kc-blueprint-row">
        <h2>{courseTitle || "Course structure"}</h2>
        {status ? <span className="studio-draft">{status}</span> : null}
        {controls.startOver ? (
          <button className="ghost" type="button" onClick={() => setResetOpen(true)}>
            Start over
          </button>
        ) : null}
      </div>
      {resetError ? (
        <p className="banner" role="alert">
          {resetError}
        </p>
      ) : null}
      {resetOpen ? (
        <div className="kc-confirm" role="dialog" aria-modal="true" aria-label="Start over">
          <p>Start over clears the draft. Deleting components also removes the ones already on this course.</p>
          <div className="kc-pipeline-actions">
            <button className="ghost" type="button" onClick={() => void confirmStartOver("draft")}>
              Reset draft only
            </button>
            <button className="button" type="button" onClick={() => void confirmStartOver("delete-components")}>
              Start over and delete components
            </button>
            <button className="ghost" type="button" onClick={() => setResetOpen(false)}>
              Cancel
            </button>
          </div>
        </div>
      ) : null}
      <ul className="kc-outline-pages" aria-label="Course pages">
        {PAGES.map((page) => (
          <li key={page.id}>
            <a
              className={`kc-outline-link${panel === page.id ? " is-on" : ""}`}
              href={pageHref(page.panel)}
              aria-current={panel === page.id ? "page" : undefined}
            >
              {page.label}
            </a>
          </li>
        ))}
      </ul>
      {(structure?.groups ?? []).map((group, groupIndex) => (
        <section key={`${group.title ?? "group"}-${groupIndex}`} aria-label={group.title || "Components"}>
          {group.title ? (
            <div className="kc-blueprint-row">
              <h3>{group.title}</h3>
              {typeof group.unit_index === "number" && controls.deleteUnit ? (
                <form
                  action={deleteKcUnit}
                  onSubmit={(event) => {
                    if (!window.confirm(`Delete ${group.title} and its components?`)) event.preventDefault();
                  }}
                >
                  <input type="hidden" name="course_id" value={courseId} />
                  <KcSurfaceField surface={surface} />
                  <input type="hidden" name="unit_index" value={group.unit_index} />
                  {mode === "chat" ? <input type="hidden" name="mode" value="chat" /> : null}
                  <button className="ghost" type="submit">
                    Delete unit
                  </button>
                </form>
              ) : null}
            </div>
          ) : null}
          <ul>
            {group.components.map((row) => (
              <li key={row.id} className={selectedId === row.id ? "is-on" : undefined}>
                <a className={`kc-outline-link${selectedId === row.id ? " is-on" : ""}`} href={lessonHref(row.id)}>
                  <strong>{row.title}</strong>
                  <span>{rowStatus(row)}</span>
                </a>
                <details className="kc-row-menu">
                  <summary aria-label={`Actions for ${row.title}`}>⋯</summary>
                  <span className="kc-row-actions">
                    <form action={moveKcComponent}>
                      <input type="hidden" name="course_id" value={courseId} />
                      <KcSurfaceField surface={surface} />
                      <input type="hidden" name="id" value={row.id} />
                      <input type="hidden" name="direction" value="-1" />
                      {order.map((id) => (
                        <input key={id} type="hidden" name="order" value={id} />
                      ))}
                      <button className="ghost" type="submit" aria-label={`Move ${row.title} up`}>
                        Up
                      </button>
                    </form>
                    <form action={moveKcComponent}>
                      <input type="hidden" name="course_id" value={courseId} />
                      <KcSurfaceField surface={surface} />
                      <input type="hidden" name="id" value={row.id} />
                      <input type="hidden" name="direction" value="1" />
                      {order.map((id) => (
                        <input key={id} type="hidden" name="order" value={id} />
                      ))}
                      <button className="ghost" type="submit" aria-label={`Move ${row.title} down`}>
                        Down
                      </button>
                    </form>
                    <form
                      action={removeKcComponent}
                      onSubmit={(event) => {
                        if (!window.confirm(`Remove ${row.title}?`)) event.preventDefault();
                      }}
                    >
                      <input type="hidden" name="course_id" value={courseId} />
                      <KcSurfaceField surface={surface} />
                      <input type="hidden" name="id" value={row.id} />
                      <button className="ghost" type="submit" aria-label={`Remove ${row.title}`}>
                        Remove
                      </button>
                    </form>
                  </span>
                </details>
              </li>
            ))}
          </ul>
        </section>
      ))}
      {patches.length ? (
        <section>
          <h3>Patches</h3>
          <ul>
            {patches.map((patch) => (
              <li key={patch.id}>
                <a className={`kc-outline-link${selectedId === patch.id ? " is-on" : ""}`} href={lessonHref(patch.id)}>
                  <strong>{patch.title}</strong>
                  <span>Complete</span>
                  <em>Not a target</em>
                </a>
              </li>
            ))}
          </ul>
        </section>
      ) : null}
      <form className="kc-add" action={addKcComponent}>
        <input type="hidden" name="course_id" value={courseId} />
        <KcSurfaceField surface={surface} />
        <label>
          Add a lesson
          <input aria-label="New lesson title" name="title" required />
        </label>
        <button className="button" type="submit">
          Add lesson
        </button>
      </form>
    </div>
  );
}
