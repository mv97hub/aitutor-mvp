export type KcItemGoal = {
  id: string;
  text: string;
  priority: string;
  status: string;
  evidence: { kind: string; state: string }[];
  child_view: string;
};

export type KcItemsPayload = {
  big_question: string;
  goals: KcItemGoal[];
  core_total: number;
  core_shown: number;
  evidence_total: number;
  evidence_done: number;
  open_check?: { id: string; question: string; options: string[]; item_ids: string[] };
  last_check?: {
    id: string;
    question?: string;
    options?: string[];
    item_ids?: string[];
    picked_index: number;
    correct: boolean;
    correct_index: number;
    counted: string;
    sureness?: string;
  };
  buttons: { id: string; label: string; intent: string; item_id: string }[];
  signals: { key: string; label: string; value: number }[];
  strength_line: string;
  notes: { after_seq: number; text: string }[];
  ready_to_close: boolean;
  retry_goal_ids: string[];
  wonders?: { id: string; text: string; source: string; status: string }[];
  offered_wonder?: { text: string } | null;
  finished?: {
    verdict: string;
    goals: { id: string; text: string; status: string; level_shown: number; child_view: string }[];
  };
};

export function ringFraction(shown: number, total: number): number {
  if (total <= 0) return 0;
  return Math.max(0, Math.min(1, shown / total));
}

export function answeredCheckCard(
  last: KcItemsPayload["last_check"] | undefined,
): NonNullable<KcItemsPayload["open_check"]> | null {
  if (!last?.question || !last.options?.length) return null;
  return { id: last.id, question: last.question, options: last.options, item_ids: last.item_ids ?? [] };
}

export function goalStateLabel(status: string): string {
  if (status === "shown") return "Got it";
  if (status === "shown_with_help") return "Got it with a hint";
  if (status === "working") return "Working on it";
  return "Not yet";
}

export function howOutcomeWasMet(status: string): string {
  if (status === "shown") return "On your own";
  if (status === "shown_with_help") return "With a hint";
  if (status === "working") return "Working on it";
  return "Not yet";
}

export function intentTag(intent: string): string {
  if (intent === "check") return "quick quiz";
  if (intent === "example") return "worked example";
  if (intent === "deeper") return "dig deeper";
  if (intent === "again" || intent === "explain") return "explain";
  if (intent === "wonder") return "question";
  if (intent === "explore_wonder") return "explore";
  if (intent === "save_wonder") return "save";
  if (intent === "continue") return "back";
  if (intent === "stuck") return "hint";
  return "";
}

export function outcomeText(goals: { id: string; text: string }[], itemIds: string[] | undefined): string {
  const id = (itemIds ?? []).find(Boolean);
  if (!id) return "";
  return goals.find((goal) => goal.id === id)?.text ?? "";
}

export function wonderOfferOpen(buttons: { intent: string }[]): boolean {
  return buttons.some((button) => button.intent === "save_wonder" || button.intent === "explore_wonder");
}

export type ChatEntry =
  | { kind: "message"; seq: number; role: string; content: string; id: string }
  | { kind: "note"; seq: number; text: string };

export function chatEntries(
  messages: { id: string; role: string; content: string; seq: number }[],
  notes: { after_seq: number; text: string }[],
): ChatEntry[] {
  const entries: ChatEntry[] = messages.map((message) => ({
    kind: "message",
    seq: message.seq,
    role: message.role,
    content: message.content,
    id: message.id,
  }));
  for (const note of notes) {
    entries.push({ kind: "note", seq: note.after_seq, text: note.text });
  }
  return entries.sort((left, right) => {
    if (left.seq !== right.seq) return left.seq - right.seq;
    if (left.kind === right.kind) return 0;
    return left.kind === "message" ? -1 : 1;
  });
}
