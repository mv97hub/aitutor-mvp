"use client";

import { useEffect, useState } from "react";

import { api } from "@/lib/api";

type NotesPayload = {
  notes: { id: string; kind: string; label?: string; text: string; source: string; last_reinforced?: string; course_title?: string }[];
  suggestions: { id: string; field: string; value: string; reason: string }[];
  field?: string;
  value?: string;
};

function kindLabel(note: { kind: string; label?: string }): string {
  if (note.label) return note.label;
  if (note.kind === "want") return "Want";
  if (note.kind === "stuck") return "Stuck";
  if (note.kind === "what_works") return "What works";
  if (note.kind === "self_view") return "Self view";
  if (note.kind === "interest") return "Interest";
  return note.kind;
}

function dateLabel(value?: string): string {
  if (!value) return "";
  const when = new Date(value);
  if (Number.isNaN(when.getTime())) return "";
  return when.toLocaleDateString();
}

export function LearnerNotes({
  studentId,
  onAccept,
}: {
  studentId: string;
  onAccept?: (field: string, value: string) => void;
}) {
  const [data, setData] = useState<NotesPayload | null>(null);
  const [error, setError] = useState("");

  async function load() {
    try {
      setData(await api<NotesPayload>(`/kc/students/${studentId}/learner-notes`));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load notes.");
    }
  }

  useEffect(() => {
    void load();
  }, [studentId]);

  async function remove(noteId: string) {
    await api(`/kc/students/${studentId}/learner-notes/${noteId}`, { method: "DELETE" });
    await load();
  }

  async function decide(suggestionId: string, action: "accept" | "dismiss") {
    const next = await api<NotesPayload>(`/kc/students/${studentId}/learner-notes/suggestions/${suggestionId}`, {
      method: "POST",
      body: JSON.stringify({ action }),
    });
    if (action === "accept" && next.field && next.value) onAccept?.(next.field, next.value);
    await load();
  }

  if (error) return <p role="alert">{error}</p>;
  if (!data) return null;
  return (
    <section className="learner-notes">
      <h3>Your tutor noticed</h3>
      {data.notes.length ? (
        <ul>
          {data.notes.map((note) => (
            <li key={note.id}>
              <span>
                {kindLabel(note)}
                {dateLabel(note.last_reinforced) ? ` · ${dateLabel(note.last_reinforced)}` : ""}
                {": "}
                {note.text}
              </span>
              <button type="button" onClick={() => void remove(note.id)}>
                Remove
              </button>
            </li>
          ))}
        </ul>
      ) : (
        <p>Nothing noted yet.</p>
      )}
      <h3>Suggested by your tutor</h3>
      {data.suggestions.length ? (
        <ul>
          {data.suggestions.map((suggestion) => (
            <li key={suggestion.id}>
              <span>{suggestion.reason} {suggestion.value}</span>
              {onAccept ? (
                <button type="button" onClick={() => void decide(suggestion.id, "accept")}>
                  Accept
                </button>
              ) : null}
              <button type="button" onClick={() => void decide(suggestion.id, "dismiss")}>
                Dismiss
              </button>
            </li>
          ))}
        </ul>
      ) : (
        <p>No suggestions right now.</p>
      )}
    </section>
  );
}
