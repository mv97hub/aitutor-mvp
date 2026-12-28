"use client";

import { Fragment, useEffect, useRef, useState } from "react";

import { api } from "@/lib/api";
import { downloadHarnessFile } from "@/lib/harness-file";
import { runStatusLine } from "@/lib/harness-background";
import { recentLines, transcriptForChat, type TranscriptLine } from "@/lib/harness-live";
import {
  HARNESS_RUN_IDENTITY_FIELDS,
  harnessRunIdentity,
  type HarnessPersonaRef,
  type HarnessRunPlan,
} from "@/lib/harness-run-identity";

type ChatRow = {
  id: string;
  status: string;
  ended_how: string;
  session_id?: string | null;
  child?: { name?: string };
  tutor_model: string;
  cost_usd: string | null;
  luna_tokens: number;
};

type SessionMessage = { role?: string; content?: string; seq?: number };

type RunRow = {
  id: string;
  status: string;
  chats: number;
  finished: number;
  created_at?: string | null;
  plan?: HarnessRunPlan | null;
  totals: { priced_cents?: number; luna_tokens?: number; cost_usd?: string | null };
};

function chatIsLive(chat: ChatRow): boolean {
  return chat.status === "running" || chat.status === "queued";
}

function chatStatusLabel(chat: ChatRow): string {
  const ended = (chat.ended_how || "").trim();
  if (!ended || ended === chat.status) return chat.status;
  return `${chat.status} · ${ended}`;
}

function LiveLines({ chatId, lines }: { chatId: string; lines: TranscriptLine[] }) {
  const shown = recentLines(lines);
  const boxRef = useRef<HTMLDivElement | null>(null);
  const last = shown.at(-1);
  useEffect(() => {
    const box = boxRef.current;
    if (!box) return;
    box.scrollTop = box.scrollHeight;
  }, [chatId, shown.length, last?.seq, last?.text]);
  return (
    <div className="harness-live-scroll" ref={boxRef}>
      <ol className="harness-transcript">
        {shown.map((line) => (
          <li key={`${chatId}-${line.seq}`} value={line.seq}>
            <strong>{line.role === "tutor" ? "Tutor" : "Child"}:</strong> {line.text}
          </li>
        ))}
      </ol>
    </div>
  );
}

export function RunsTab({
  selected,
  personas = [],
  onSelect,
}: {
  selected: string;
  personas?: HarnessPersonaRef[];
  onSelect?: (runId: string) => void;
}) {
  const [runs, setRuns] = useState<RunRow[]>([]);
  const [detail, setDetail] = useState<{ id: string; status?: string; chat_rows?: ChatRow[] } | null>(null);
  const [sessions, setSessions] = useState<Record<string, SessionMessage[]>>({});
  const [chatId, setChatId] = useState("");
  const [error, setError] = useState("");
  const [driving, setDriving] = useState("");

  async function refresh() {
    let next: RunRow[] = [];
    try {
      const body = await api<unknown>("/kc/harness/runs");
      if (!Array.isArray(body)) {
        setError("The run list did not come back as a list.");
        return;
      }
      next = body as RunRow[];
      setRuns(next);
      setError("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load runs.");
      return;
    }
    const id = selected || next[0]?.id;
    if (id && id !== selected) onSelect?.(id);
    if (!id) {
      setDetail(null);
      return;
    }
    try {
      const loaded = await api<{ id: string; status?: string; chat_rows?: ChatRow[] }>(`/kc/harness/runs/${id}`);
      setDetail(loaded);
      if (loaded.status === "running") {
        void fetch(`/api/kc/harness/runs/${id}/start`, { method: "POST" }).catch(() => undefined);
      }
      const watch = (loaded.chat_rows || []).filter((chat) => chat.session_id);
      const found = await Promise.all(
        watch.map(async (chat) => {
          try {
            const session = await api<{ messages?: SessionMessage[] }>(`/kc/tutor/sessions/${chat.session_id}`);
            return [chat.id, session.messages || []] as const;
          } catch {
            return [chat.id, null] as const;
          }
        }),
      );
      setSessions((current) => {
        const copy = { ...current };
        for (const [activeId, messages] of found) {
          if (messages) copy[activeId] = messages;
        }
        return copy;
      });
      setChatId((current) => {
        const rows = loaded.chat_rows || [];
        if (current && rows.some((chat) => chat.id === current)) return current;
        return rows.find((chat) => chatIsLive(chat))?.id || rows[0]?.id || "";
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load this run.");
    }
  }

  useEffect(() => {
    let stop = false;
    void refresh().catch((err) => {
      if (!stop) setError(err instanceof Error ? err.message : "Could not load runs.");
    });
    const timer = window.setInterval(() => {
      if (!stop) void refresh();
    }, 3000);
    return () => {
      stop = true;
      window.clearInterval(timer);
    };
  }, [selected]);

  async function act(path: string, method = "POST") {
    setError("");
    try {
      await api(path, { method });
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "That action failed.");
    }
  }

  async function start(run: RunRow) {
    setDriving(run.id);
    setError("");
    try {
      const response = await fetch(`/api/kc/harness/runs/${run.id}/start`, { method: "POST" });
      if (!response.ok) throw new Error((await response.text()) || "Could not start the run.");
      onSelect?.(run.id);
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not start the run.");
    } finally {
      setDriving("");
    }
  }

  async function stop(runId: string) {
    setError("");
    try {
      const response = await fetch(`/api/kc/harness/runs/${runId}/stop`, { method: "POST" });
      if (!response.ok) throw new Error((await response.text()) || "Could not stop the run.");
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not stop the run.");
    }
  }

  async function downloadRun(runId: string) {
    setError("");
    try {
      await downloadHarnessFile(`/api/kc/harness/runs/${runId}/download`, `harness-run-${runId}.md`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not download the run.");
    }
  }

  const rows = detail?.chat_rows || [];
  const openChat = rows.find((chat) => chat.id === chatId) || null;
  const liveLines = openChat ? transcriptForChat(openChat.id, sessions[openChat.id], []) : [];

  return (
    <section className="harness-panel">
      <h2>Runs</h2>
      {rows.length > 0 ? <p className="help">{runStatusLine(rows)}</p> : null}
      {detail?.status === "stalled" ? <p className="help">The lesson loop stopped. Start continues the queued chats.</p> : null}
      {error ? <p className="banner">{error}</p> : null}
      <div className="harness-runs-layout">
        <div className="harness-runs-main">
          <table className="harness-table">
            <thead>
              <tr>
                <th>Status</th>
                <th>Progress</th>
                <th>Priced cost</th>
                <th>Luna tokens</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {runs.map((run) => {
                const identity = harnessRunIdentity(run, personas);
                return (
                  <Fragment key={run.id}>
                    <tr className={run.id === (detail?.id || selected) ? "is-selected" : undefined}>
                      <td>
                        <button type="button" className="harness-run-pick" onClick={() => onSelect?.(run.id)}>
                          {run.status}
                        </button>
                      </td>
                      <td>
                        {run.finished}/{run.chats}
                      </td>
                      <td>{run.totals?.cost_usd ?? "—"}</td>
                      <td>{run.totals?.luna_tokens ?? 0}</td>
                      <td className="harness-actions">
                        <button type="button" disabled={driving === run.id} onClick={() => void start(run)}>
                          {driving === run.id ? "Starting" : "Start"}
                        </button>
                        <button type="button" onClick={() => void act(`/kc/harness/runs/${run.id}/pause`)}>
                          Pause
                        </button>
                        <button type="button" onClick={() => void stop(run.id)}>
                          Stop
                        </button>
                        <button type="button" onClick={() => void downloadRun(run.id)}>
                          Download
                        </button>
                        <button type="button" onClick={() => void act(`/kc/harness/runs/${run.id}`, "DELETE")}>
                          Delete
                        </button>
                      </td>
                    </tr>
                    <tr>
                      <td colSpan={5}>
                        <dl className="harness-run-identity">
                          {HARNESS_RUN_IDENTITY_FIELDS.map((field) => (
                            <Fragment key={field.key}>
                              <dt>{field.label}</dt>
                              <dd>{identity[field.key]}</dd>
                            </Fragment>
                          ))}
                        </dl>
                      </td>
                    </tr>
                  </Fragment>
                );
              })}
            </tbody>
          </table>
          <p className="help">
            Start runs the chats on the server. Closing this tab does not stop them. Stop keeps the chats already stored. Start again continues the same chat. Download is one file for the whole run. Course ids go in courses. Each child name goes in child_profiles. Cost limit is cents, the same field as cost_limit. A blank cost limit means the run had no run cap. Click a test in progress to watch the chat on the right.
          </p>
          <ul className="harness-chat-list">
            {rows.map((chat) => (
              <li key={chat.id}>
                <button
                  type="button"
                  className={chat.id === chatId ? "is-active" : undefined}
                  onClick={() => setChatId(chat.id)}
                >
                  {chat.child?.name} · {chat.tutor_model} · {chatStatusLabel(chat)} · cost {chat.cost_usd ?? "blank"} · luna {chat.luna_tokens}
                </button>
              </li>
            ))}
          </ul>
        </div>
        <aside className="harness-live harness-live-panel" aria-live="polite">
          <h3>Chat in progress</h3>
          {openChat ? (
            <>
              <p>
                {openChat.child?.name || "Test child"} · {chatStatusLabel(openChat)}
              </p>
              {liveLines.length > 0 ? (
                <LiveLines chatId={openChat.id} lines={liveLines} />
              ) : (
                <p className="help">
                  {openChat.session_id
                    ? "Waiting for the first tutor message."
                    : chatIsLive(openChat)
                      ? "Queued. The chat appears here when the tutor starts."
                      : "This chat has no transcript yet."}
                </p>
              )}
            </>
          ) : (
            <p className="help">Click a test in progress to watch the chat update here.</p>
          )}
        </aside>
      </div>
    </section>
  );
}
