"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";

export function LearnMobileLessonBar({
  backHref,
  coursePathHref,
  title,
  outcomeLabel,
  goalsOpen = false,
  onOpenGoals,
  onFeedback,
  feedbackSaved = false,
  debugOpen = false,
  showDebug = false,
  onDebug,
  onOpenGuidebook,
}: {
  backHref: string;
  coursePathHref: string;
  title: string;
  outcomeLabel?: string | null;
  goalsOpen?: boolean;
  onOpenGoals?: () => void;
  onFeedback?: () => void;
  feedbackSaved?: boolean;
  debugOpen?: boolean;
  showDebug?: boolean;
  onDebug?: () => void;
  onOpenGuidebook?: () => void;
}) {
  const [menuOpen, setMenuOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!menuOpen) return;
    function onPointer(event: MouseEvent) {
      if (rootRef.current && !rootRef.current.contains(event.target as Node)) {
        setMenuOpen(false);
      }
    }
    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape") setMenuOpen(false);
    }
    window.addEventListener("mousedown", onPointer);
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("mousedown", onPointer);
      window.removeEventListener("keydown", onKey);
    };
  }, [menuOpen]);

  function closeMenu() {
    setMenuOpen(false);
  }

  return (
    <div className="learn-mobile-lesson-bar" ref={rootRef}>
      <Link href={backHref} className="learn-mobile-lesson-back" aria-label="Back">
        ←
      </Link>
      <strong className="learn-mobile-lesson-title">{title}</strong>
      {outcomeLabel ? <span className="learn-mobile-lesson-count">{outcomeLabel}</span> : null}
      {onOpenGoals ? (
        <button
          type="button"
          className="learn-mobile-lesson-goals"
          aria-expanded={goalsOpen}
          aria-controls="learn-session-sheet"
          onClick={() => {
            closeMenu();
            onOpenGoals();
          }}
        >
          Goals
        </button>
      ) : null}
      <button
        type="button"
        className="learn-mobile-lesson-more"
        aria-label="More"
        aria-expanded={menuOpen}
        aria-controls="learn-mobile-lesson-menu"
        onClick={() => setMenuOpen((open) => !open)}
      >
        ⋯
      </button>
      {menuOpen ? (
        <div id="learn-mobile-lesson-menu" className="learn-mobile-lesson-menu" role="menu">
          <Link href={coursePathHref} role="menuitem" onClick={closeMenu}>
            Course Path
          </Link>
          {onFeedback ? (
            <button
              type="button"
              role="menuitem"
              onClick={() => {
                closeMenu();
                onFeedback();
              }}
            >
              {feedbackSaved ? "Saved" : "Feedback"}
            </button>
          ) : null}
          {showDebug && onDebug ? (
            <button
              type="button"
              role="menuitem"
              aria-pressed={debugOpen}
              onClick={() => {
                closeMenu();
                onDebug();
              }}
            >
              {debugOpen ? "Hide Debug" : "Debug"}
            </button>
          ) : null}
          {onOpenGuidebook ? (
            <button
              type="button"
              role="menuitem"
              onClick={() => {
                closeMenu();
                onOpenGuidebook();
              }}
            >
              Guidebook
            </button>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
