"use client";

import Link from "next/link";

import { BrandMark } from "@/components/BrandMark";
import { LearnTutorAvatar, type MascotMood } from "@/components/learn/art/KinderCharacters";
import {
  BoltIcon,
  CrownIcon,
  GuidebookIcon,
  LockIcon,
  SilverMedalIcon,
  StarIcon,
} from "@/components/learn/art/KinderIcons";
import { SoundToggleButton } from "@/components/learn/art/SoundToggleButton";
import { MemoryWarmupCard } from "@/components/learn/MemoryWarmupCard";
import type { KcBlockProgress, KcProgress, KcTutorSession } from "@/lib/kc";
import { canSelectTopic, crownTierForUnit, displayChildStatus, isTopicLocked, patchCardsForProgress, topicStars } from "@/lib/learn";
import { playTap } from "@/lib/learn-sound";
import type { TutorProfile } from "@/lib/types";

export type TutorMood = "ready" | "thinking" | "first_try" | "retry";

const MOOD_LINE: Record<TutorMood, string> = {
  ready: "Ready to explore together!",
  thinking: "Thinking of a great hint...",
  first_try: "Boom! Nailed it on the first try!",
  retry: "Let's break this down step by step.",
};

function mascotMoodFor(mood: TutorMood): MascotMood {
  if (mood === "thinking") return "thinking";
  if (mood === "first_try") return "celebrating";
  if (mood === "retry") return "encouraging";
  return "idle";
}

export function LearnCourseBar({
  homeHref,
  coursePathHref,
  title,
  done,
  total,
  stars,
  tutor,
  debugOpen = false,
  showDebug = false,
  feedbackSaved = false,
  panelOpen,
  sessionOpen,
  onFeedback,
  onDebug,
  onPanel,
  onOpenGuidebook,
  onSession,
}: {
  homeHref: string;
  coursePathHref?: string;
  title: string;
  done: number;
  total: number;
  stars: number;
  tutor: { name?: string; avatar_preset?: string; avatar_url?: string | null; description?: string };
  debugOpen?: boolean;
  showDebug?: boolean;
  feedbackSaved?: boolean;
  panelOpen: boolean;
  sessionOpen?: boolean;
  onFeedback?: () => void;
  onDebug?: () => void;
  onPanel: () => void;
  onOpenGuidebook?: () => void;
  onSession?: () => void;
}) {
  const displayName = tutor.name === "Default" ? "Kinder" : tutor.name || "Kinder";
  return (
    <header className="learn-course-bar">
      <BrandMark />
      <div className="learn-course-title">
        <Link href={coursePathHref || homeHref} className="learn-back">
          {coursePathHref ? "← Course Path" : "← Back to My Courses"}
        </Link>
        <h1>{title}</h1>
        <span className="learn-pill dfa-inline-eyebrow">
          <span>
            {done}/{total} Topics Done ·
          </span>
          <StarIcon size={14} />
          <span>{stars}</span>
        </span>
      </div>
      <div className="learn-course-tools">
        {onFeedback ? (
          <button
            type="button"
            className="learn-btn learn-feedback-toggle"
            aria-haspopup="dialog"
            onClick={onFeedback}
          >
            <span aria-live="polite">{feedbackSaved ? "Saved" : "Feedback"}</span>
          </button>
        ) : null}
        {showDebug && onDebug ? (
          <button
            type="button"
            className="learn-btn learn-debug-toggle"
            aria-pressed={debugOpen}
            aria-expanded={debugOpen}
            aria-controls="kc-debug-panel"
            onClick={onDebug}
          >
            {debugOpen ? "Hide Debug" : "Debug"}
          </button>
        ) : null}
        {onOpenGuidebook ? (
          <button
            type="button"
            className="learn-btn ghost"
            onClick={() => {
              playTap();
              onOpenGuidebook();
            }}
          >
            <GuidebookIcon size={16} />
            <span>Guidebook</span>
          </button>
        ) : null}
        <button type="button" className="learn-btn ghost learn-panel-toggle" aria-pressed={panelOpen} aria-expanded={panelOpen} onClick={onPanel}>
          Quest map
        </button>
        <button
          type="button"
          className="learn-btn ghost learn-session-toggle"
          aria-pressed={sessionOpen}
          aria-expanded={sessionOpen}
          aria-controls="learn-session-sheet"
          onClick={onSession}
        >
          This session
        </button>
        <SoundToggleButton compact />
        <span className="learn-tutor-chip" title={tutor.description || displayName}>
          <LearnTutorAvatar preset={tutor.avatar_preset} avatarUrl={tutor.avatar_url} name={displayName} size="sm" />
          <strong>{displayName}</strong>
        </span>
      </div>
    </header>
  );
}

export function LearnQuestPanel({
  tutor,
  mood,
  progress,
  session,
  activeId,
  studentId,
  courseId,
  onOpenTopic,
}: {
  tutor: TutorProfile;
  mood: TutorMood;
  progress: KcProgress | null;
  session: KcTutorSession | null;
  activeId: string;
  studentId?: string;
  courseId?: string;
  onOpenTopic: (kcId: string) => void;
}) {
  const allUnits = progress?.units ?? [];
  const byCode = new Map(allUnits.map((unit) => [unit.code, unit.title]));
  const topics = allUnits.filter((unit) => !unit.patch);
  const patchCards = patchCardsForProgress(progress);
  const discovered = topics.filter((unit) => unit.status === "completed" && (unit.core_truth || "").trim());
  const warmups = progress?.warmups ?? [];
  const displayName = tutor.name === "Default" ? "Kinder" : tutor.name || "Kinder";

  return (
    <div className="learn-quest-stack">
      <article className={`learn-companion is-mood-${mood}${mood === "thinking" ? " is-thinking" : ""}`}>
        <LearnTutorAvatar
          preset={tutor.avatar_preset}
          avatarUrl={tutor.avatar_url}
          name={displayName}
          size="lg"
          mood={mascotMoodFor(mood)}
          interactive
        />
        <h2>{displayName}</h2>
        <p>{tutor.description || "Your guide for this course."}</p>
        <p className="learn-mood" role="status">
          {MOOD_LINE[mood]}
        </p>
      </article>
      {patchCards.map((card) => (
        <article key={card.id} className="learn-warmup-card dfa-patch-card" aria-label="2-Min Foundation Boost">
          <div className="learn-warmup-head">
            <div>
              <p className="eyebrow dfa-inline-eyebrow">
                <BoltIcon size={15} />
                <span>2-Min Foundation Boost</span>
              </p>
              <strong>{card.title}</strong>
            </div>
          </div>
          <p className="learn-quiet">{card.reason}</p>
          <button
            type="button"
            className="learn-btn primary"
            onClick={() => {
              playTap();
              onOpenTopic(card.id);
            }}
          >
            Start Foundation Boost →
          </button>
        </article>
      ))}
      {studentId && courseId && warmups.length > 0 ? (
        <MemoryWarmupCard studentId={studentId} courseId={courseId} warmups={warmups} />
      ) : null}
      <ol className="learn-trail" aria-label="Course quest trail">
        {topics.map((unit, index) => {
          const label = displayChildStatus(unit.child_status, unit.status, unit.mastery);
          const locked = isTopicLocked(unit);
          const selectable = canSelectTopic(unit);
          const crown = crownTierForUnit(unit);
          const prereqNames = (unit.prerequisite_codes ?? [])
            .map((code) => byCode.get(code) || code)
            .filter(Boolean);
          const shown = locked
            ? prereqNames.length > 0
              ? `Locked · Requires: ${prereqNames.join(", ")}`
              : "Locked"
            : crown === "gold_independent"
              ? "Mastered · Gold Crown"
              : crown === "silver_guided"
                ? unit.practice_bonus
                  ? "Completed · Guided (Bonus Ready)"
                  : "Completed · Guided"
                : label;
          const active = unit.id === activeId;
          const stars = topicStars(unit);
          return (
            <li key={unit.id} className={`is-${label.toLowerCase().replace(/\s+/g, "-")}${active ? " is-here" : ""}`}>
              <button
                type="button"
                disabled={!selectable}
                aria-disabled={!selectable}
                title={locked && prereqNames.length > 0 ? `Requires: ${prereqNames.join(", ")}` : undefined}
                onClick={() => {
                  if (selectable) {
                    playTap();
                    onOpenTopic(unit.id);
                  }
                }}
              >
                <span className="learn-trail-index">
                  {locked ? (
                    <LockIcon size={15} />
                  ) : crown === "gold_independent" ? (
                    <CrownIcon size={17} />
                  ) : crown === "silver_guided" ? (
                    <SilverMedalIcon size={16} />
                  ) : (
                    index + 1
                  )}
                </span>
                <span>
                  <strong>Topic {index + 1}</strong>
                  <small>{unit.title}</small>
                  <small>
                    {active ? "Here Now" : shown}
                    {unit.status === "completed" ? ` · ★ ${stars}` : ""}
                  </small>
                  {active && session?.block_progress?.length ? <BlockDots blocks={session.block_progress} /> : null}
                </span>
              </button>
            </li>
          );
        })}
      </ol>
      <article className="learn-discovered">
        <h2>What I&apos;ve discovered</h2>
        {discovered.length === 0 ? <p className="learn-quiet">Core ideas show up here as you finish topics.</p> : null}
        <ul>
          {discovered.map((unit) => (
            <li key={unit.id}>
              <strong>{unit.title}</strong>
              <p>{unit.core_truth}</p>
            </li>
          ))}
        </ul>
      </article>
    </div>
  );
}

function BlockDots({ blocks }: { blocks: KcBlockProgress[] }) {
  const active = blocks.find((item) => item.status === "active");
  const step = (active?.index ?? blocks.filter((item) => item.status === "completed").length) + 1;
  return (
    <span className="learn-dots" aria-label={`Step ${Math.min(step, blocks.length)} of ${blocks.length}`}>
      {blocks.map((item) => (
        <i key={item.id} className={`is-${item.status}`} />
      ))}
      <em>
        Step {Math.min(step, blocks.length)} of {blocks.length}
      </em>
    </span>
  );
}
