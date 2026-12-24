"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";

import { GuidebookIcon, StarIcon } from "@/components/learn/art/KinderIcons";
import { SoundToggleButton } from "@/components/learn/art/SoundToggleButton";
import { KcLesson } from "@/components/learn/KcLesson";
import { type ReachLevelRequest } from "@/components/learn/items/GoalsPanel";
import { GoalsSessionRail } from "@/components/learn/items/GoalsSessionRail";
import { ItemLesson } from "@/components/learn/items/ItemLesson";
import { LearnQuestPanel, type TutorMood } from "@/components/learn/LearnQuestPanel";
import { UnitGuidebookDrawer } from "@/components/learn/path/UnitGuidebookDrawer";
import { SessionPanels } from "@/components/learn/SessionPanels";
import type { KcProgress, KcTutorCourse, KcTutorSession } from "@/lib/kc";
import { friendlyStrength, STAR_TOOLTIP, stageBarPercent, topicStars } from "@/lib/learn";
import { learnMobileCoursePath, learnMobileHome, nextOpenTopic } from "@/lib/learn-mobile";
import type { Student, TutorProfile } from "@/lib/types";

type MobileSheet = "goals" | "settings" | "quest" | null;

export function LearnMobileTutor({
  studentId,
  courseId,
  courseTitle,
  stars,
  progress,
  session: initialSession,
  error,
  tutor,
  model,
  coursePathHref,
  learner = null,
  course = null,
}: {
  studentId: string;
  courseId: string;
  courseTitle: string;
  stars: number;
  progress: KcProgress | null;
  session: KcTutorSession | null;
  error: string | null;
  tutor: TutorProfile;
  model: string;
  coursePathHref?: string;
  learner?: Student | null;
  course?: KcTutorCourse | null;
}) {
  const router = useRouter();
  const [sheet, setSheet] = useState<MobileSheet>(null);
  const [reachLevel, setReachLevel] = useState<ReachLevelRequest | null>(null);
  const [guidebookOpen, setGuidebookOpen] = useState(false);
  const [mood, setMood] = useState<TutorMood>("ready");
  const [session, setSession] = useState(initialSession);
  const [liveStars, setLiveStars] = useState(stars);
  const activeId = session?.kc_id || "";
  const nextTopic = nextOpenTopic(progress?.units ?? [], activeId);
  const currentTopic = (progress?.units ?? []).find((unit) => !unit.patch && unit.id === activeId) ?? null;
  const activePathUnit =
    (progress?.path_units ?? []).find((u) => u.stones.some((s) => s.kc_id === activeId)) ??
    progress?.path_units?.[0] ??
    null;
  const homeHref = learnMobileHome(studentId);
  const goalsLesson = session?.recipe === "item_walk" && Boolean(session.items);

  function openTopic(kcId: string) {
    setSheet(null);
    router.push(learnMobileCoursePath(studentId, courseId, { kc: kcId }));
    router.refresh();
  }

  useEffect(() => {
    setSession(initialSession);
  }, [initialSession]);
  useEffect(() => {
    setLiveStars(stars);
  }, [stars]);

  useEffect(() => {
    if (!sheet) return;
    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape") setSheet(null);
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [sheet]);

  useEffect(() => {
    const viewport = window.visualViewport;
    const shell = document.querySelector(".learn-mobile-chat");
    if (!viewport || !(shell instanceof HTMLElement)) return;
    const screen = viewport;
    const node = shell;
    function pinToVisibleScreen() {
      node.style.height = `${screen.height}px`;
      node.style.top = `${screen.offsetTop}px`;
    }
    pinToVisibleScreen();
    screen.addEventListener("resize", pinToVisibleScreen);
    screen.addEventListener("scroll", pinToVisibleScreen);
    return () => {
      screen.removeEventListener("resize", pinToVisibleScreen);
      screen.removeEventListener("scroll", pinToVisibleScreen);
    };
  }, []);

  return (
    <main className="learn-mobile-chat ds-shell">
      <header className="learn-mobile-bar">
        <Link href={coursePathHref || homeHref} className="learn-mobile-back">
          {coursePathHref ? "← Path" : "← Back"}
        </Link>
        <h1>{session?.title || courseTitle}</h1>
        <span className="learn-stars" title={STAR_TOOLTIP}>
          <StarIcon size={15} />
          <span>{liveStars}</span>
        </span>
        <SoundToggleButton compact />
        {activePathUnit ? (
          <button
            type="button"
            className="learn-mobile-quests"
            aria-label="Unit Guidebook"
            onClick={() => setGuidebookOpen(true)}
          >
            <GuidebookIcon size={16} />
          </button>
        ) : null}
        {goalsLesson ? (
          <>
            <button
              type="button"
              className="learn-mobile-quests"
              aria-expanded={sheet === "goals"}
              aria-controls="learn-mobile-key-success-sheet"
              onClick={() => setSheet("goals")}
            >
              Topic Goals
            </button>
            <button
              type="button"
              className="learn-mobile-quests"
              aria-expanded={sheet === "settings"}
              aria-controls="learn-mobile-settings-sheet"
              onClick={() => setSheet("settings")}
            >
              Settings
            </button>
          </>
        ) : null}
        <button
          type="button"
          className="learn-mobile-quests"
          aria-expanded={sheet === "quest"}
          aria-controls="learn-mobile-quest-sheet"
          onClick={() => setSheet("quest")}
        >
          Quest map
        </button>
      </header>
      {session ? (
        <>
          <div className="dfa-mobile-stage-progress">
            <span>
              Step {Math.min((session.active_block_index ?? session.step) + 1, session.total_blocks || 1)} of{" "}
              {session.total_blocks || 1}
              {session.active_substep_label ? ` · ${session.active_substep_label}` : ""}
            </span>
            <span
              className="learn-step-bar"
              role="progressbar"
              aria-label="Stage progress"
              aria-valuemin={0}
              aria-valuemax={100}
              aria-valuenow={stageBarPercent(session)}
            >
              <i style={{ width: `${stageBarPercent(session)}%` }} />
            </span>
          </div>
          {error ? (
            <div className="banner" role="alert">
              <p>{error}</p>
            </div>
          ) : null}
          {session.recipe === "item_walk" ? (
            <ItemLesson
              key={session.id}
              session={session}
              model={model}
              courseHref={coursePathHref || learnMobileCoursePath(studentId, courseId)}
              onSession={(next) => setSession(next)}
              reachLevel={reachLevel}
              onReachLevelHandled={() => setReachLevel(null)}
              learnMode
            />
          ) : (
          <KcLesson
            key={session.id}
            session={session}
            model={model}
            activeTutor={tutor}
            learnMode
            onActivity={setMood}
            nextTopic={nextTopic ? { id: nextTopic.id, title: nextTopic.title } : null}
            homeHref={homeHref}
            topicCompleteStars={currentTopic ? topicStars(currentTopic) : 0}
            topicStrength={friendlyStrength(currentTopic?.what_was_strong)}
            onOpenTopic={openTopic}
            courseDone={Boolean(progress?.course_complete) && session.status === "completed" && !nextTopic}
            hideComposerWhileChoosing
            coursePathHref={coursePathHref}
          />
          )}
        </>
      ) : (
        <div className="ds-empty">
          <p>{error || "This course is opening."}</p>
        </div>
      )}
      {sheet === "goals" && session?.recipe === "item_walk" && session.items ? (
        <div className="learn-mobile-sheet-root">
          <button type="button" className="learn-mobile-sheet-backdrop" aria-label="Close topic goals" onClick={() => setSheet(null)} />
          <div
            id="learn-mobile-key-success-sheet"
            className="learn-mobile-sheet"
            role="dialog"
            aria-modal="true"
            aria-labelledby="learn-mobile-key-success-title"
          >
            <header>
              <h2 id="learn-mobile-key-success-title">Topic Goals and progress</h2>
              <button type="button" className="learn-btn" onClick={() => setSheet(null)}>
                Close
              </button>
            </header>
            <GoalsSessionRail
              items={session.items}
              session={session}
              progress={progress}
              course={course}
              learner={learner}
              tutorConfig={tutor.kc_tutor_config}
              onSaved={() => router.refresh()}
              onReachLevel={
                session.status === "completed"
                  ? undefined
                  : (request) => {
                      setReachLevel(request);
                      setSheet(null);
                    }
              }
            />
          </div>
        </div>
      ) : null}
      {sheet === "settings" && session?.recipe === "item_walk" ? (
        <div className="learn-mobile-sheet-root">
          <button type="button" className="learn-mobile-sheet-backdrop" aria-label="Close settings" onClick={() => setSheet(null)} />
          <div
            id="learn-mobile-settings-sheet"
            className="learn-mobile-sheet"
            role="dialog"
            aria-modal="true"
            aria-labelledby="learn-mobile-settings-title"
          >
            <header>
              <h2 id="learn-mobile-settings-title">Tutor settings</h2>
              <button type="button" className="learn-btn" onClick={() => setSheet(null)}>
                Close
              </button>
            </header>
            <SessionPanels
              progress={progress}
              course={course}
              session={session}
              learner={learner}
              tutorConfig={tutor.kc_tutor_config}
              onSaved={() => router.refresh()}
              settingsOnly
            />
          </div>
        </div>
      ) : null}
      {sheet === "quest" && session ? (
        <div className="learn-mobile-sheet-root">
          <button type="button" className="learn-mobile-sheet-backdrop" aria-label="Close quest map" onClick={() => setSheet(null)} />
          <div
            id="learn-mobile-quest-sheet"
            className="learn-mobile-sheet"
            role="dialog"
            aria-modal="true"
            aria-labelledby="learn-mobile-quest-title"
          >
            <header>
              <h2 id="learn-mobile-quest-title">Quest map</h2>
              <button type="button" className="learn-btn" onClick={() => setSheet(null)}>
                Close
              </button>
            </header>
            <LearnQuestPanel
              tutor={tutor}
              mood={mood}
              progress={progress}
              session={session}
              activeId={activeId}
              studentId={studentId}
              courseId={courseId}
              onOpenTopic={openTopic}
            />
          </div>
        </div>
      ) : null}
      {guidebookOpen && activePathUnit ? (
        <UnitGuidebookDrawer unit={activePathUnit} onClose={() => setGuidebookOpen(false)} />
      ) : null}
    </main>
  );
}
