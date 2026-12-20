"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";

import { AlwaysRow } from "@/components/learn/items/AlwaysRow";
import { GoalLine } from "@/components/learn/items/GoalLine";
import { QuickCheckCard } from "@/components/learn/items/QuickCheckCard";
import { ReplyButtons } from "@/components/learn/items/ReplyButtons";
import { TopicComplete } from "@/components/learn/items/TopicComplete";
import type { KcTutorSession } from "@/lib/kc";
import {
  answeredCheckCard,
  asksForQuestion,
  canGoDeeper,
  isPlaceholderQuestion,
  lessonThread,
  type KcItemGoal,
} from "@/lib/kc-items";

export function ItemLesson({
  session,
  model,
  courseHref,
  onSession,
  goDeeper,
  onGoDeeperHandled,
}: {
  session: KcTutorSession;
  model: string;
  courseHref: string;
  onSession: (session: KcTutorSession) => void;
  goDeeper?: KcItemGoal | null;
  onGoDeeperHandled?: () => void;
}) {
  const [live, setLive] = useState(session);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [askOpen, setAskOpen] = useState(false);
  const started = useRef("");
  const deeperSent = useRef("");
  const answerRef = useRef<HTMLTextAreaElement>(null);
  const items = live.items;

  useEffect(() => {
    setLive(session);
  }, [session]);

  useEffect(() => {
    if (!askOpen) return;
    answerRef.current?.focus();
  }, [askOpen]);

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

  function publish(next: KcTutorSession) {
    setLive(next);
    onSession(next);
  }

  async function send(answer: string, extra: Record<string, unknown> = {}) {
    const cleaned = answer.trim();
    if (!cleaned || busy) return;
    if (extra.intent === "wonder" && isPlaceholderQuestion(cleaned)) {
      setAskOpen(true);
      setDraft("");
      return;
    }
    setBusy(true);
    setError("");
    setAskOpen(false);
    if (extra.intent === "save_wonder" && live.items?.offered_wonder?.text && live.items) {
      const text = live.items.offered_wonder.text;
      const wonders = [...(live.items.wonders ?? [])];
      if (!wonders.some((wonder) => wonder.text === text)) {
        wonders.push({ id: `pending-${text}`, text, source: "child", status: "saved" });
      }
      publish({
        ...live,
        items: { ...live.items, wonders, offered_wonder: null },
      });
    }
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
      publish(next);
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
      publish(next);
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

  useEffect(() => {
    if (!goDeeper || busy || live.status === "completed") return;
    const key = `${live.id}:${goDeeper.id}:${live.revision ?? 0}`;
    if (deeperSent.current === key) return;
    deeperSent.current = key;
    onGoDeeperHandled?.();
    void send(`I want to go deeper on: ${goDeeper.text}`, { intent: "deeper", itemId: goDeeper.id });
  }, [busy, goDeeper, live.id, live.revision, live.status, onGoDeeperHandled]);

  const entries = lessonThread(live.messages, items?.notes ?? [], items?.last_check, items?.open_check);
  const lastAssistant = [...live.messages].reverse().find((message) => message.role === "assistant");
  const answeredCheck = items?.open_check ? null : answeredCheckCard(items?.last_check);
  const showReplies = Boolean(items && lastAssistant && live.status !== "completed" && !items.open_check && !busy);
  const waiting = busy && !live.needs_speech;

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
          ) : entry.kind === "check" && answeredCheck ? (
            <QuickCheckCard
              key={answeredCheck.id}
              check={answeredCheck}
              last={items?.last_check}
              goals={items?.goals ?? []}
              disabled
              onAnswer={() => undefined}
            />
          ) : entry.kind === "message" ? (
            <p key={entry.id} className={entry.role === "user" ? "il-child" : "il-tutor"}>
              {entry.content}
            </p>
          ) : null,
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
        ) : null}
        {waiting || (live.needs_speech && busy) ? (
          <p className="il-tutor il-waiting" aria-live="polite">
            The tutor is thinking…
          </p>
        ) : null}
        {showReplies && items ? (
          <ReplyButtons
            buttons={items.buttons}
            goals={items.goals}
            disabled={busy}
            onPick={(button) => {
              if (asksForQuestion(button)) {
                setAskOpen(true);
                setDraft("");
                return;
              }
              void send(button.label, { intent: button.intent, itemId: button.item_id || undefined });
            }}
          />
        ) : null}
      </div>
      {items?.ready_to_close && live.status !== "completed" ? (
        <div className="il-finish-bar">
          <p>You can finish this topic, or go deeper.</p>
          <button type="button" className="il-finish" disabled={busy} onClick={() => void finish()}>
            Finish topic
          </button>
          {(items.goals ?? [])
            .filter((goal) => canGoDeeper(goal, items.finish_depth))
            .slice(0, 3)
            .map((goal) => (
              <button
                key={goal.id}
                type="button"
                className="il-go-deeper"
                disabled={busy}
                onClick={() =>
                  void send(`I want to go deeper on: ${goal.text}`, { intent: "deeper", itemId: goal.id })
                }
              >
                Go deeper: {goal.text}
              </button>
            ))}
        </div>
      ) : null}
      {items?.finished ? <TopicComplete items={items} courseHref={courseHref} /> : null}
      {live.status !== "completed" && !live.needs_speech ? (
        <>
          <AlwaysRow
            disabled={busy}
            onPick={(label, intent) => {
              if (intent === "wonder") {
                setAskOpen(true);
                setDraft("I wonder ");
                return;
              }
              void send(label, { intent });
            }}
          />
          <form onSubmit={submit}>
            <label>
              Your answer
              <textarea
                ref={answerRef}
                value={draft}
                onChange={(event) => setDraft(event.target.value)}
                disabled={busy}
                placeholder={askOpen ? "What's your question?" : undefined}
              />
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
