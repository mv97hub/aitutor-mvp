export type StageChatRow = {
  id: string;
  status: string;
  updated_at: string;
  kc_id: string;
  course_id: string;
};

export type StageSessionAction = { kind: "load"; sessionId: string } | { kind: "open" };

/** Resume an open chat, else the latest finished chat, else start one. */
export function stageSessionAction(chats: StageChatRow[], courseId: string, kcId: string): StageSessionAction {
  const matches = chats
    .filter((chat) => chat.kc_id === kcId && chat.course_id === courseId)
    .sort((a, b) => b.updated_at.localeCompare(a.updated_at));
  const inProgress = matches.find((chat) => chat.status === "in_progress");
  if (inProgress) return { kind: "load", sessionId: inProgress.id };
  const completed = matches.find((chat) => chat.status === "completed");
  if (completed) return { kind: "load", sessionId: completed.id };
  return { kind: "open" };
}
