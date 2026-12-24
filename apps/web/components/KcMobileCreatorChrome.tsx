"use client";

import { useEffect, useState, type ReactNode } from "react";

import { KcCourseList } from "@/components/KcCourseList";
import { KcMobileProgress } from "@/components/KcMobileProgress";
import { KcNewCourse } from "@/components/KcNewCourse";
import { creatorPageHref, studioHref, type CreatorSurface } from "@/lib/kc-creator-surface";
import type { MobileCreatorProgress } from "@/lib/kc-mobile-progress";

type Overlay = "menu" | "courses" | "chat" | null;

export function KcMobileCreatorChrome({
  kind,
  surface = "mobile",
  courseId,
  courseTitle,
  mode = "wizard",
  courses,
  coursesPanel,
  chatOpenLabel = "Draft chat",
  showChat = false,
  progress = null,
}: {
  kind: "studio" | "creator";
  surface?: CreatorSurface;
  courseId: string | null;
  courseTitle: string | null;
  mode?: "wizard" | "chat";
  courses: { id: string; title: string; ready: boolean }[];
  coursesPanel?: ReactNode;
  chatOpenLabel?: string;
  showChat?: boolean;
  progress?: MobileCreatorProgress | null;
}) {
  const [overlay, setOverlay] = useState<Overlay>(null);

  useEffect(() => {
    if (!overlay) return;
    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape") setOverlay(null);
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [overlay]);

  useEffect(() => {
    const shell = document.querySelector(".kc-mobile-creator");
    if (!shell) return;
    shell.classList.toggle("is-chat-open", overlay === "chat");
    return () => shell.classList.remove("is-chat-open");
  }, [overlay]);

  const studio = studioHref(surface, courseId ? { course: courseId } : {});
  const chat = courseId ? studioHref(surface, { course: courseId, mode: "chat" }) : studio;
  const creator = courseId ? creatorPageHref(surface, { course: courseId }) : creatorPageHref(surface);
  const desktop = kind === "studio" ? studioHref("desktop", courseId ? { course: courseId } : {}) : creatorPageHref("desktop", courseId ? { course: courseId } : {});

  return (
    <div className="kc-mobile-chrome">
      <div className="kc-mobile-bar">
        <button
          type="button"
          className="kc-mobile-bar-btn"
          aria-label="Menu"
          aria-expanded={overlay === "menu"}
          aria-controls="kc-mobile-menu"
          onClick={() => setOverlay((value) => (value === "menu" ? null : "menu"))}
        >
          Menu
        </button>
        <p className="kc-mobile-bar-title">{courseTitle || (kind === "studio" ? "Mobile course creator" : "Mobile topic creator")}</p>
        <button
          type="button"
          className="kc-mobile-bar-btn"
          aria-expanded={overlay === "courses"}
          aria-controls="kc-mobile-courses"
          onClick={() => setOverlay((value) => (value === "courses" ? null : "courses"))}
        >
          {kind === "studio" ? "Courses" : "Components"}
        </button>
        {showChat ? (
          <button
            type="button"
            className="kc-mobile-bar-btn"
            aria-expanded={overlay === "chat"}
            aria-controls="kc-mobile-chat"
            onClick={() => setOverlay((value) => (value === "chat" ? null : "chat"))}
          >
            {chatOpenLabel}
          </button>
        ) : null}
      </div>
      {progress ? <KcMobileProgress progress={progress} /> : null}
      {overlay === "menu" || overlay === "courses" ? (
        <div className="kc-mobile-overlay" role="presentation">
          <button
            type="button"
            className="kc-mobile-overlay-backdrop"
            aria-label={overlay === "menu" ? "Close creator menu" : "Close courses"}
            onClick={() => setOverlay(null)}
          />
          {overlay === "menu" ? (
            <nav id="kc-mobile-menu" className="kc-mobile-sheet" aria-label="Creator pages">
              <div className="kc-mobile-sheet-head">
                <h2>Creator pages</h2>
                <button type="button" className="ghost" onClick={() => setOverlay(null)}>
                  Close
                </button>
              </div>
              <a href={studio} aria-current={kind === "studio" && mode !== "chat" ? "page" : undefined}>
                Course structure
              </a>
              {courseId ? (
                <a href={chat} aria-current={kind === "studio" && mode === "chat" ? "page" : undefined}>
                  Course chat
                </a>
              ) : null}
              {courseId ? (
                <a href={creator} aria-current={kind === "creator" ? "page" : undefined}>
                  Topic creator
                </a>
              ) : null}
              <a href="/manage-kc-courses">Manage KC courses</a>
              <a href={desktop}>Desktop creator</a>
              <a href="/menu">App menu</a>
            </nav>
          ) : (
            <div id="kc-mobile-courses" className="kc-mobile-sheet" role="dialog" aria-modal="true" aria-label={kind === "studio" ? "Courses" : "Components"}>
              <div className="kc-mobile-sheet-head">
                <h2>{kind === "studio" ? "Courses" : "Components"}</h2>
                <button type="button" className="ghost" onClick={() => setOverlay(null)}>
                  Close
                </button>
              </div>
              {coursesPanel ?? (
                <>
                  <KcNewCourse surface={surface} />
                  <KcCourseList
                    courses={courses}
                    activeId={courseId}
                    hrefBase={`${studioHref(surface)}?course=`}
                    alwaysOpen
                  />
                </>
              )}
            </div>
          )}
        </div>
      ) : null}
      {showChat && overlay === "chat" ? (
        <div className="kc-mobile-chat-close-row">
          <button type="button" className="kc-mobile-bar-btn" onClick={() => setOverlay(null)}>
            Close chat
          </button>
        </div>
      ) : null}
    </div>
  );
}
