"use client";

import { buildCheckFeedbackSheet } from "@/lib/learn";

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
  return (
    <div className={`dfa-check-sheet tone-${sheet.tone}`} role="status" aria-live="polite">
      <div className="dfa-check-sheet-copy">
        <strong>{sheet.headline}</strong>
        <p>{sheet.detail}</p>
      </div>
      <div className="dfa-check-sheet-actions">
        {sheet.showFollowUpAction && onAskFollowUp ? (
          <button type="button" className="learn-btn ghost" onClick={onAskFollowUp}>
            💬 Ask a follow-up
          </button>
        ) : null}
        <button type="button" className="learn-btn primary" onClick={onContinue}>
          Got it →
        </button>
      </div>
    </div>
  );
}
