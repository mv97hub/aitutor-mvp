"use client";

import { useEffect } from "react";

import { KinderMascot } from "@/components/learn/art/KinderCharacters";
import { BoltIcon, CheckBadgeIcon, CompassIcon, StarIcon } from "@/components/learn/art/KinderIcons";
import { buildCheckFeedbackSheet } from "@/lib/learn";
import { playCorrect, playRetry, playTap } from "@/lib/learn-sound";

export function CheckFeedbackSheet({
  award,
  firstTry,
  revealed,
  fastTrackMessage,
  onContinue,
  onAskFollowUp,
}: {
  award: number;
  firstTry: boolean;
  revealed: boolean;
  fastTrackMessage?: string | null;
  onContinue: () => void;
  onAskFollowUp?: () => void;
}) {
  const sheet = buildCheckFeedbackSheet({ award, firstTry, revealed, fastTrackMessage });
  const cleanHeadline = sheet.headline.replace(/^[⚡★✦🧭]\s*/, "");

  useEffect(() => {
    if (sheet.tone === "amber") {
      playRetry();
    } else {
      playCorrect();
    }
  }, [sheet.tone, sheet.headline]);

  const icon = fastTrackMessage ? (
    <BoltIcon size={20} />
  ) : sheet.tone === "gold" ? (
    <StarIcon size={20} />
  ) : sheet.tone === "teal" ? (
    <CheckBadgeIcon size={20} />
  ) : (
    <CompassIcon size={20} />
  );

  return (
    <div className={`dfa-check-sheet tone-${sheet.tone}`} role="status" aria-live="polite">
      <div className="dfa-check-sheet-lead">
        <KinderMascot
          size={52}
          mood={sheet.tone === "amber" ? "encouraging" : "celebrating"}
          prop={sheet.tone === "gold" ? "star" : "none"}
        />
        <div className="dfa-check-sheet-copy">
          <strong className="dfa-inline-eyebrow">
            {icon}
            <span>{cleanHeadline}</span>
          </strong>
          <p>{sheet.detail}</p>
        </div>
      </div>
      <div className="dfa-check-sheet-actions">
        {sheet.showFollowUpAction && onAskFollowUp ? (
          <button
            type="button"
            className="learn-btn ghost"
            onClick={() => {
              playTap();
              onAskFollowUp();
            }}
          >
            Ask a follow-up
          </button>
        ) : null}
        <button
          type="button"
          className="learn-btn primary"
          onClick={() => {
            playTap();
            onContinue();
          }}
        >
          Got it →
        </button>
      </div>
    </div>
  );
}
