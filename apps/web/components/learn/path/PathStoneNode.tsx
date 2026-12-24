"use client";

import { useState } from "react";

import { LearnTutorAvatar } from "@/components/learn/art/KinderCharacters";
import {
  BoltIcon,
  CompassIcon,
  CrownIcon,
  LockIcon,
  SilverMedalIcon,
  SparkIcon,
  StarIcon,
  TrophyIcon,
} from "@/components/learn/art/KinderIcons";
import type { KcPathStone } from "@/lib/kc";
import { playRetry, playTap } from "@/lib/learn-sound";
import type { TutorProfile } from "@/lib/types";

export function PathStoneNode({
  stone,
  offsetPx,
  isFrontier,
  tutor,
  onActivate,
  onWarmup,
}: {
  stone: KcPathStone;
  offsetPx: number;
  isFrontier: boolean;
  tutor: TutorProfile;
  onActivate: () => void;
  onWarmup?: () => void;
}) {
  const [lockPopover, setLockPopover] = useState(false);
  const examLocked = stone.stone_type === "post_exam" && stone.child_status === "Locked";
  const visibleStatus = examLocked
    ? "Locked"
    : stone.child_status === "In Progress"
      ? "In Progress"
      : stone.child_status === "Mastered" || stone.child_status === "Completed"
        ? stone.child_status
        : isFrontier
          ? "Up Next"
          : "";
  const segTotal = Math.max(stone.ring_segments?.total ?? 1, 1);
  const segDone = Math.min(stone.ring_segments?.done ?? 0, segTotal);
  const pct = stone.status === "completed" ? 100 : Math.round((segDone / segTotal) * 100);
  const radius = 42;
  const circumference = 2 * Math.PI * radius;
  const dashOffset = circumference - (pct / 100) * circumference;

  const coreIcon = examLocked ? (
    <LockIcon size={28} />
  ) : stone.stone_type === "pre_exam" ? (
    <CompassIcon size={32} />
  ) : stone.stone_type === "post_exam" ? (
    <TrophyIcon size={32} />
  ) : stone.stone_type === "patch" ? (
    <BoltIcon size={30} />
  ) : stone.crown_tier === "gold_independent" ? (
    <CrownIcon size={34} />
  ) : stone.crown_tier === "silver_guided" ? (
    <SilverMedalIcon size={32} />
  ) : stone.stone_type === "synthesis" ? (
    <StarIcon size={30} />
  ) : (
    <SparkIcon size={30} />
  );

  return (
    <div
      className={`dfa-stone-row is-${stone.stone_type}${isFrontier ? " is-frontier" : ""}${examLocked ? " is-locked" : ""}`}
      style={{ transform: `translateX(${offsetPx}px)` }}
      data-stone-id={stone.id}
    >
      {isFrontier ? (
        <div className="dfa-frontier-callout">
          <span className="dfa-start-pill">
            {stone.child_status === "In Progress" ? "CONTINUE STAGE" : "START STAGE"}
          </span>
        </div>
      ) : null}

      <div className="dfa-stone-anchor">
        {isFrontier ? (
          <div className="dfa-stone-companion" aria-hidden="true">
            <LearnTutorAvatar
              preset={tutor.avatar_preset}
              avatarUrl={tutor.avatar_url}
              name={tutor.name}
              size="md"
              mood="curious"
            />
          </div>
        ) : null}

        <button
          type="button"
          className={`dfa-stone-btn crown-${stone.crown_tier}${isFrontier ? " is-pulsing" : ""}`}
          aria-disabled={examLocked}
          aria-label={visibleStatus ? `${stone.title} (${visibleStatus})` : stone.title}
          onClick={() => {
            if (examLocked) {
              playRetry();
              setLockPopover((prev) => !prev);
              return;
            }
            playTap();
            onActivate();
          }}
        >
          <span className="dfa-stone-gloss" aria-hidden="true" />
          <svg className="dfa-stone-ring" viewBox="0 0 96 96" aria-hidden="true">
            <circle cx="48" cy="48" r={radius} className="dfa-stone-ring-track" />
            {pct > 0 ? (
              <circle
                cx="48"
                cy="48"
                r={radius}
                className="dfa-stone-ring-fill"
                strokeDasharray={circumference}
                strokeDashoffset={dashOffset}
              />
            ) : null}
          </svg>
          <span className="dfa-stone-core">{coreIcon}</span>
        </button>

        {stone.needs_warmup && onWarmup ? (
          <button
            type="button"
            className="dfa-stone-warmup-chip"
            onClick={() => {
              playTap();
              onWarmup();
            }}
          >
            <BoltIcon size={15} />
            <span>{stone.freshness_pct}% · 2-Min Boost</span>
          </button>
        ) : null}
      </div>

      <div className="dfa-stone-caption">
        <strong>{stone.title}</strong>
        <small>
          {stone.crown_tier === "gold_independent"
            ? "Mastered · Gold Crown"
            : stone.crown_tier === "silver_guided"
              ? "Completed · Guided"
              : stone.stone_type === "pre_exam"
                ? "Optional 3-min check"
                : stone.stone_type === "post_exam"
                  ? examLocked
                    ? "Finish stages to unlock"
                    : "Ready for Final Trophy!"
                  : visibleStatus || "\u00a0"}
        </small>
      </div>

      {examLocked && lockPopover ? (
        <div className="dfa-lock-popover" role="status">
          <strong>Locked Stage</strong>
          <p>
            {stone.prerequisite_titles.length > 0
              ? `Finish first: ${stone.prerequisite_titles.join(", ")}`
              : "Complete the earlier stages on your path to unlock this one!"}
          </p>
        </div>
      ) : null}
    </div>
  );
}
