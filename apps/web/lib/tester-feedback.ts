/** Product notes written during a lesson. The transcript stays the source of truth. */

export const TESTER_NOTE_LIMIT = 2000;

/** Row id for notes saved before any line, or after that line was removed. */
export const TESTER_FEEDBACK_BEFORE = "tester-feedback-before";

export type TesterNote = {
  id: string;
  created_at: string;
  session_id: string;
  anchor_message_id: string | null;
  anchor_seq: number | null;
  student_id: string;
  display_name: string;
  goal_id: string;
  course_title: string;
  kc_id: string;
  kc_title: string;
  step_label: string;
  active_block_type: string;
  active_substep_label: string;
  reply_in_flight: boolean;
  note: string;
  suggestion: string;
  tutor_profile_id?: string | null;
  tutor_model?: string;
};

type TranscriptLine = { id: string; seq: number };

/** The transcript row this note belongs on. The message id wins. The seq is the fallback. */
export function testerNoteGroup(note: Pick<TesterNote, "anchor_message_id" | "anchor_seq">, messages: TranscriptLine[]): string {
  if (note.anchor_message_id && messages.some((message) => message.id === note.anchor_message_id)) {
    return note.anchor_message_id;
  }
  if (note.anchor_seq != null) {
    const match = messages.find((message) => message.seq === note.anchor_seq);
    if (match) return match.id;
  }
  return TESTER_FEEDBACK_BEFORE;
}

export function placeTesterNotes<T extends Pick<TesterNote, "anchor_message_id" | "anchor_seq" | "created_at">>(
  messages: TranscriptLine[],
  notes: T[],
): { byMessageId: Map<string, T[]>; before: T[] } {
  const byMessageId = new Map<string, T[]>();
  const before: T[] = [];
  const ordered = [...notes].sort((a, b) => a.created_at.localeCompare(b.created_at));
  for (const note of ordered) {
    const group = testerNoteGroup(note, messages);
    if (group === TESTER_FEEDBACK_BEFORE) {
      before.push(note);
      continue;
    }
    const list = byMessageId.get(group) ?? [];
    list.push(note);
    byMessageId.set(group, list);
  }
  return { byMessageId, before };
}

export function testerNoteFirstLine(note: string): string {
  return (note.split(/\r?\n/, 1)[0] ?? "").trim();
}

export function testerNotePreview(note: string, limit = 180): string {
  const line = testerNoteFirstLine(note);
  if (line.length <= limit) return line;
  return `${line.slice(0, limit - 1)}…`;
}

export function testerFeedbackChatPath(sessionId: string, noteId: string): string {
  const params = new URLSearchParams({ session: sessionId, feedback: noteId });
  return `/admin/kc-chats?${params.toString()}`;
}
