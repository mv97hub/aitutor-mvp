"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";

import { AlwaysRow } from "@/components/learn/items/AlwaysRow";
import { GoalLine } from "@/components/learn/items/GoalLine";
import { QuickCheckCard } from "@/components/learn/items/QuickCheckCard";
import { ReplyButtons } from "@/components/learn/items/ReplyButtons";
import { TopicComplete } from "@/components/learn/items/TopicComplete";
import type { KcTutorSession } from "@/lib/kc";
import { answeredCheckCard, chatEntries } from "@/lib/kc-items";

export function ItemLesson({
  session,
  model,
  courseHref,
  onSession,
}: {
  session: KcTutorSession;
  model: string;
  courseHref: string;
  onSession: (session: KcTutorSession) => void;
}) {
  const [live, setLive] = useState(session);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const started = useRef("");
  const items = live.items;

  useEffect(() => {
    setLive(session);
  }, [session]);

  useEffect(() => {
    if (!live.needs_speech || started.current === live.id) return;
    started.current = live.id;
    setBusy(true);
    void fetch("/api/kc/tutor/speak", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ sessionId: live.id, model, turnId: crypto.randomUUID(), revision: live.revision ?? 0 }),
    })
      .then(async (response) => {
        if (!response.ok) throw new Error((await response.text()).trim() || "The tutor could not open the lesson.");
        const next = (await response.json()) as KcTutorSession;
        setLive(next);
        onSession(next);
      })
      .catch((err: unknown) => setError(err instanceof Error ? err.message : "The tutor could not open the lesson."))
      .finally(() => setBusy(false));
  }, [live.id, live.needs_speech, live.revision, model, onSession]);

  async function send(answer: string, extra: Record<string, unknown> = {}) {
    const cleaned = answer.trim();
    if (!cleaned || busy) return;
    setBusy(true);
    setError("");
    try {
      const response = await fetch("/api/kc/tutor/answer", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          sessionId: live.id,
          answer: cleaned,
          model,
          turnId: crypto.randomUUID(),
          revision: live.revision ?? 0,
          ...extra,
        }),
      });
      if (!response.ok) throw new Error((await response.text()).trim() || "The tutor could not answer.");
      const next = (await response.json()) as KcTutorSession;
      setLive(next);
      onSession(next);
      setDraft("");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "The tutor could not answer.");
    } finally {
      setBusy(false);
    }
  }

  async function finish() {
    setBusy(true);
    setError("");
    try {
      const response = await fetch("/api/kc/tutor/finish", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ sessionId: live.id, revision: live.revision ?? 0 }),
      });
      if (!response.ok) throw new Error((await response.text()).trim() || "The topic could not be finished.");
      const next = (await response.json()) as KcTutorSession;
      setLive(next);
      onSession(next);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "The topic could not be finished.");
    } finally {
      setBusy(false);
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    void send(draft);
  }

  const entries = chatEntries(live.messages, items?.notes ?? []);
  const lastAssistant = [...live.messages].reverse().find((message) => message.role === "assistant");
  const answeredCheck = items?.open_check ? null : answeredCheckCard(items?.last_check);
  const showReplies = Boolean(items && lastAssistant && live.status !== "completed" && !items.open_check);

  return (
    <div className="il-lesson">
      {error ? (
        <p className="banner" role="alert">
          {error}
        </p>
      ) : null}
      <div className="il-thread">
        {entries.map((entry) =>
          entry.kind === "note" ? (
            <GoalLine key={`note-${entry.seq}-${entry.text}`} text={entry.text} />
          ) : (
            <p key={entry.id} className={entry.role === "user" ? "il-child" : "il-tutor"}>
              {entry.content}
            </p>
          ),
        )}
        {items?.open_check && live.status !== "completed" ? (
          <QuickCheckCard
            key={items.open_check.id}
            check={items.open_check}
            last={items.last_check}
            goals={items.goals}
            disabled={busy}
            onAnswer={(choiceIndex, sureness, text) =>
              void send(text, { checkId: items.open_check?.id, choiceIndex, sureness })
            }
          />
        ) : answeredCheck && live.status !== "completed" ? (
          <QuickCheckCard
            key={answeredCheck.id}
            check={answeredCheck}
            last={items?.last_check}
            goals={items?.goals ?? []}
            disabled
            onAnswer={() => undefined}
          />
        ) : null}
        {showReplies && items ? (
          <ReplyButtons
            buttons={items.buttons}
            goals={items.goals}
            disabled={busy}
            onPick={(button) => void send(button.label, { intent: button.intent, itemId: button.item_id || undefined })}
          />
        ) : null}
      </div>
      {items?.ready_to_close && live.status !== "completed" ? (
        <button type="button" className="il-finish" disabled={busy} onClick={() => void finish()}>
          Finish topic
        </button>
      ) : null}
      {items?.finished ? <TopicComplete items={items} courseHref={courseHref} /> : null}
      {live.status !== "completed" && !live.needs_speech ? (
        <>
          <AlwaysRow
            disabled={busy}
            onPick={(label, intent) => {
              if (intent === "wonder") {
                setDraft("I wonder ");
                return;
              }
              void send(label, { intent });
            }}
          />
          <form onSubmit={submit}>
            <label>
              Your answer
              <textarea value={draft} onChange={(event) => setDraft(event.target.value)} disabled={busy} />
            </label>
            <button type="submit" disabled={busy || !draft.trim()}>
              Send
            </button>
          </form>
        </>
      ) : null}
    </div>
  );
}
