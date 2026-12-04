"use client";

import { useState } from "react";

import { TutorAvatar } from "@/components/TutorAvatar";
import type { KcPathStone } from "@/lib/kc";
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
  const locked = stone.child_status === "Locked";
  const segTotal = Math.max(stone.ring_segments?.total ?? 1, 1);
  const segDone = Math.min(stone.ring_segments?.done ?? 0, segTotal);
  const pct = stone.status === "completed" ? 100 : Math.round((segDone / segTotal) * 100);
  const radius = 38;
  const circumference = 2 * Math.PI * radius;
  const dashOffset = circumference - (pct / 100) * circumference;

  const icon = locked
    ? "🔒"
    : stone.stone_type === "pre_exam"
      ? "🧭"
      : stone.stone_type === "post_exam"
        ? "🏆"
        : stone.stone_type === "patch"
          ? "⚡"
          : stone.crown_tier === "gold_independent"
            ? "👑"
            : stone.crown_tier === "silver_guided"
              ? "🥈"
              : stone.stone_type === "synthesis"
                ? "🌟"
                : "✦";

  return (
    <div
      className={`dfa-stone-row is-${stone.stone_type}${isFrontier ? " is-frontier" : ""}${locked ? " is-locked" : ""}`}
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
            <TutorAvatar
              preset={tutor.avatar_preset}
              avatarUrl={tutor.avatar_url}
              name={tutor.name}
              size="md"
            />
          </div>
        ) : null}

        <button
          type="button"
          className={`dfa-stone-btn crown-${stone.crown_tier}${isFrontier ? " is-pulsing" : ""}`}
          aria-disabled={locked}
          aria-label={`${stone.title} (${stone.child_status})`}
          onClick={() => {
            if (locked) {
              setLockPopover((prev) => !prev);
              return;
            }
            onActivate();
          }}
        >
          <svg className="dfa-stone-ring" viewBox="0 0 88 88" aria-hidden="true">
            <circle cx="44" cy="44" r={radius} className="dfa-stone-ring-track" />
            {pct > 0 ? (
              <circle
                cx="44"
                cy="44"
                r={radius}
                className="dfa-stone-ring-fill"
                strokeDasharray={circumference}
                strokeDashoffset={dashOffset}
              />
            ) : null}
          </svg>
          <span className="dfa-stone-core">{icon}</span>
        </button>

        {stone.needs_warmup && onWarmup ? (
          <button type="button" className="dfa-stone-warmup-chip" onClick={onWarmup}>
            🏋️ {stone.freshness_pct}% · 2-Min Boost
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
                  ? locked
                    ? "Finish stages to unlock"
                    : "Ready for Final Trophy!"
                  : stone.child_status}
        </small>
      </div>

      {locked && lockPopover ? (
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
