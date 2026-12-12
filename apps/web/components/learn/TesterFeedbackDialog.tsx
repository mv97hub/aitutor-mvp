"use client";

import { useEffect, useState } from "react";

import { api } from "@/lib/api";
import type { KcTutorSession } from "@/lib/kc";
import { TESTER_NOTE_LIMIT } from "@/lib/tester-feedback";

export function TesterFeedbackDialog({
  session,
  replyInFlight,
  onClose,
  onSaved,
}: {
  session: KcTutorSession | null;
  replyInFlight: boolean;
  onClose: () => void;
  onSaved: () => void;
}) {
  const [note, setNote] = useState("");
  const [suggestion, setSuggestion] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (event.key !== "Escape") return;
      event.preventDefault();
      event.stopPropagation();
      onClose();
    }
    window.addEventListener("keydown", onKey, true);
    return () => window.removeEventListener("keydown", onKey, true);
  }, [onClose]);

  async function send() {
    const cleaned = note.trim();
    if (!session) return;
    if (!cleaned) {
      setError("Say what feedback you want to provide.");
      return;
    }
    if (cleaned.length > TESTER_NOTE_LIMIT || suggestion.trim().length > TESTER_NOTE_LIMIT) {
      setError("Keep each field under 2,000 characters.");
      return;
    }
    const latest = session.messages[session.messages.length - 1];
    setSaving(true);
    setError(null);
    try {
      await api(`/kc/tutor/sessions/${session.id}/tester-notes`, {
        method: "POST",
        body: JSON.stringify({
          note: cleaned,
          suggestion: suggestion.trim(),
          anchor_message_id: latest?.id ?? null,
          reply_in_flight: replyInFlight,
        }),
      });
      onSaved();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save that feedback.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="prompt-backdrop" role="presentation" onMouseDown={onClose}>
      <div
        className="prompt-dialog learn-dialog tester-feedback-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="tester-feedback-title"
        onMouseDown={(event) => event.stopPropagation()}
      >
        <header>
          <div>
            <h2 id="tester-feedback-title">Feedback</h2>
            <p>This stays with the lesson. It does not change the tutor&apos;s next reply.</p>
          </div>
          <button type="button" className="learn-btn ghost" onClick={onClose}>
            Cancel
          </button>
        </header>
        <div className="prompt-body">
          {session ? (
            <form
              className="tester-feedback-form"
              onSubmit={(event) => {
                event.preventDefault();
                void send();
              }}
            >
              <label>
                What feedback do you want to provide
                <textarea
                  value={note}
                  maxLength={TESTER_NOTE_LIMIT}
                  required
                  rows={4}
                  onChange={(event) => setNote(event.target.value)}
                />
              </label>
              <label>
                What would you suggest be changed to make the app better
                <span className="optional">Optional</span>
                <textarea
                  value={suggestion}
                  maxLength={TESTER_NOTE_LIMIT}
                  rows={4}
                  onChange={(event) => setSuggestion(event.target.value)}
                />
              </label>
              {error ? (
                <p className="banner" role="alert">
                  {error}
                </p>
              ) : null}
              <div className="learn-actions">
                <span />
                <button type="submit" className="learn-btn primary" disabled={saving}>
                  {saving ? "Saving…" : "Send"}
                </button>
              </div>
            </form>
          ) : (
            <p>This lesson is still opening.</p>
          )}
        </div>
      </div>
    </div>
  );
}
