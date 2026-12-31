"use client";

import { useEffect, useLayoutEffect, useRef, useState, type FormEvent } from "react";

import { ComposerPills, type ComposerFill } from "@/components/learn/items/ComposerPills";
import { GoalLine } from "@/components/learn/items/GoalLine";
import type { ReachLevelRequest } from "@/components/learn/items/GoalsPanel";
import { LessonDiagram } from "@/components/learn/items/LessonDiagram";
import { QuickCheckCard } from "@/components/learn/items/QuickCheckCard";
import { TopicComplete } from "@/components/learn/items/TopicComplete";
import { ListenButton } from "@/components/learn/speech/ListenButton";
import { VoiceComposerControls } from "@/components/learn/speech/VoiceComposerControls";
import { useTutorSpeech } from "@/components/learn/speech/useTutorSpeech";
import { tutorAudioManager } from "@/lib/audio-manager";
import {
  ITEM_VOICE_CACHE_SCOPE,
  SURENESS_CHOICES,
  SURENESS_SPEECH,
  handsFreeLessonSpeech,
  quickCheckSpeech,
} from "@/lib/item-voice";
import type { KcTutorSession } from "@/lib/kc";
import {
  answeredCheckCard,
  checkLevelLine,
  effectiveActiveGoalId,
  finishDepthLabel,
  isPlaceholderQuestion,
  lessonThread,
  nextStepItems,
  pendingChildEcho,
  reachLevelLine,
  requestedDepthFromLine,
  type KcItemGoal,
} from "@/lib/kc-items";
import { lessonDiagramCaption, readLessonDiagram } from "@/lib/lesson-diagram";
import { asCourseOutlines } from "@/lib/course-outlines";
import { spokenChoiceIndex } from "@/lib/spoken-choice";
import { readTutorStream } from "@/lib/tutor-reply-stream";

async function readTutorPayload(response: Response, onReply: (text: string) => void): Promise<KcTutorSession> {
  if (!response.ok) throw new Error((await response.text()).trim() || "The tutor could not answer.");
  const type = response.headers.get("content-type") || "";
  if (type.includes("text/event-stream")) return (await readTutorStream(response, onReply)) as KcTutorSession;
  return (await response.json()) as KcTutorSession;
}

function listenText(content: string, diagram: unknown): string {
  const figure = readLessonDiagram(diagram);
  return figure ? `${content} ${lessonDiagramCaption(figure)}` : content;
}

export function ItemLesson({
  session,
  model,
  courseHref,
  onSession,
  selectedGoalId,
  reachLevel,
  onReachLevelHandled,
  moveOn,
  onMoveOnHandled,
  finishRequested = false,
  onFinishHandled,
  learnMode = false,
  voiceSuspended = false,
}: {
  session: KcTutorSession;
  model: string;
  courseHref: string;
  onSession: (session: KcTutorSession) => void;
  selectedGoalId?: string | null;
  reachLevel?: ReachLevelRequest | null;
  onReachLevelHandled?: () => void;
  moveOn?: KcItemGoal | null;
  onMoveOnHandled?: () => void;
  finishRequested?: boolean;
  onFinishHandled?: () => void;
  learnMode?: boolean;
  voiceSuspended?: boolean;
}) {
  const [live, setLive] = useState(session);
  const [draft, setDraft] = useState("");
  const [pending, setPending] = useState<{ intent: string; itemId?: string; depth?: string } | null>(null);
  const [pendingLine, setPendingLine] = useState<{ text: string; priorMatches: number } | null>(null);
  const [busy, setBusy] = useState(false);
  const [streamingReply, setStreamingReply] = useState("");
  const [error, setError] = useState("");
  const [askOpen, setAskOpen] = useState(false);
  const [checkPick, setCheckPick] = useState<number | null>(null);
  const [cancelAutoSendSignal, setCancelAutoSendSignal] = useState(0);
  const started = useRef("");
  const reachFilled = useRef("");
  const moveOnSent = useRef("");
  const finishSent = useRef(false);
  const answerRef = useRef<HTMLTextAreaElement>(null);
  const lessonRef = useRef<HTMLDivElement>(null);
  const draftValueRef = useRef("");
  const sendingRef = useRef(false);
  const lastAutoPlayedId = useRef("");
  const lastSurenessCheckId = useRef("");
  draftValueRef.current = draft;
  const items = live.items;
  const speech = useTutorSpeech({
    studentId: live.student_id,
    courseId: live.course_id,
    sessionId: live.id,
    surface: "lesson",
    enabled: learnMode && !voiceSuspended,
  });

  useEffect(() => {
    setLive(session);
  }, [session]);

  useEffect(() => {
    setCheckPick(null);
  }, [items?.open_check?.id]);

  useEffect(() => {
    if (!askOpen) return;
    answerRef.current?.focus();
  }, [askOpen]);

  useEffect(() => {
    return () => {
      tutorAudioManager.stop();
    };
  }, []);

  useEffect(() => {
    if (!voiceSuspended) return;
    tutorAudioManager.stop();
    setCancelAutoSendSignal((n) => n + 1);
  }, [voiceSuspended]);

  useEffect(() => {
    if (!live.needs_speech || started.current === live.id) return;
    started.current = live.id;
    setBusy(true);
    setStreamingReply("");
    void fetch("/api/kc/tutor/speak", {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
      body: JSON.stringify({
        sessionId: live.id,
        model,
        turnId: crypto.randomUUID(),
        revision: live.revision ?? 0,
        stream: true,
      }),
    })
      .then(async (response) => {
        const next = await readTutorPayload(response, setStreamingReply);
        setLive(next);
        onSession(next);
      })
      .catch((err: unknown) => setError(err instanceof Error ? err.message : "The tutor could not open the lesson."))
      .finally(() => {
        setStreamingReply("");
        setBusy(false);
      });
  }, [live.id, live.needs_speech, live.revision, model, onSession]);

  const lastAssistant = [...live.messages].reverse().find((message) => message.role === "assistant");

  useEffect(() => {
    if (!learnMode || voiceSuspended || !speech.ttsAvailable) return;
    if (!speech.autoPlayReplies && !speech.handsFree) return;
    if (!lastAssistant || !lastAssistant.content.trim()) return;
    if (lastAutoPlayedId.current === lastAssistant.id) return;
    lastAutoPlayedId.current = lastAssistant.id;
    const spoken = listenText(lastAssistant.content, lastAssistant.diagram);
    const text = speech.handsFree
      ? handsFreeLessonSpeech({
          reply: spoken,
          buttons: [],
          openCheck: items?.open_check ?? null,
        })
      : spoken;
    void tutorAudioManager.play({
      id: `msg-${lastAssistant.id}`,
      text,
      studentId: live.student_id,
      courseId: live.course_id,
      sessionId: live.id,
      surface: "lesson",
      presetId: speech.voicePreset,
      speed: speech.speed,
      cacheScope: ITEM_VOICE_CACHE_SCOPE,
      explicitUserIntent: false,
    });
  }, [
    items?.open_check,
    lastAssistant,
    learnMode,
    live.course_id,
    live.id,
    live.student_id,
    speech.autoPlayReplies,
    speech.handsFree,
    speech.speed,
    speech.ttsAvailable,
    speech.voicePreset,
    voiceSuspended,
  ]);

  useEffect(() => {
    if (!learnMode || voiceSuspended || !speech.handsFree || !speech.ttsAvailable) return;
    if (checkPick === null || !items?.open_check) return;
    if (lastSurenessCheckId.current === `${items.open_check.id}:${checkPick}`) return;
    lastSurenessCheckId.current = `${items.open_check.id}:${checkPick}`;
    void tutorAudioManager.play({
      id: `sure-${items.open_check.id}`,
      text: SURENESS_SPEECH,
      studentId: live.student_id,
      courseId: live.course_id,
      sessionId: live.id,
      surface: "lesson",
      presetId: speech.voicePreset,
      speed: speech.speed,
      cacheScope: ITEM_VOICE_CACHE_SCOPE,
      explicitUserIntent: false,
    });
  }, [
    checkPick,
    items?.open_check,
    learnMode,
    live.course_id,
    live.id,
    live.student_id,
    speech.handsFree,
    speech.speed,
    speech.ttsAvailable,
    speech.voicePreset,
    voiceSuspended,
  ]);

  function publish(next: KcTutorSession) {
    setLive(next);
    onSession(next);
  }

  async function send(answer: string, extra: Record<string, unknown> = {}) {
    const cleaned = answer.trim();
    if (!cleaned || busy || sendingRef.current) return;
    sendingRef.current = true;
    tutorAudioManager.stop();
    setCancelAutoSendSignal((n) => n + 1);
    if (extra.intent === "wonder" && isPlaceholderQuestion(cleaned)) {
      setAskOpen(true);
      setDraft("");
      sendingRef.current = false;
      return;
    }
    const priorMatches = live.messages.filter((message) => message.role === "user" && message.content === cleaned).length;
    setBusy(true);
    setStreamingReply("");
    setError("");
    setAskOpen(false);
    setPendingLine({ text: cleaned, priorMatches });
    setDraft("");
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
        headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
        body: JSON.stringify({
          sessionId: live.id,
          answer: cleaned,
          model,
          turnId: crypto.randomUUID(),
          revision: live.revision ?? 0,
          stream: true,
          ...extra,
        }),
      });
      const next = await readTutorPayload(response, setStreamingReply);
      publish(next);
      setPendingLine(null);
      setPending(null);
    } catch (err: unknown) {
      setPendingLine(null);
      setDraft((current) => (current.trim() ? current : cleaned));
      setError(err instanceof Error ? err.message : "The tutor could not answer.");
    } finally {
      sendingRef.current = false;
      setStreamingReply("");
      setBusy(false);
    }
  }

  function fillComposer(next: ComposerFill) {
    tutorAudioManager.stop();
    setCancelAutoSendSignal((n) => n + 1);
    setAskOpen(Boolean(next.ask));
    setDraft(next.ask ? "" : next.text);
    setPending({ intent: next.intent, itemId: next.itemId, depth: next.depth });
    answerRef.current?.focus();
  }

  function handleSpoken(text: string) {
    const spoken = text.trim();
    if (!spoken) return;
    const openCheck = live.items?.open_check;
    if (openCheck && live.status !== "completed") {
      if (checkPick === null) {
        const optionAt = spokenChoiceIndex(spoken, openCheck.options);
        if (optionAt !== null) {
          setCheckPick(optionAt);
          return;
        }
      } else {
        const sureAt = spokenChoiceIndex(
          spoken,
          SURENESS_CHOICES.map((item) => item.label),
        );
        const sureness = sureAt !== null ? SURENESS_CHOICES[sureAt] : null;
        const choice = openCheck.options[checkPick];
        if (sureness && choice) {
          void send(choice, { checkId: openCheck.id, choiceIndex: checkPick, sureness: sureness.id });
          return;
        }
      }
    }
    const explicitGoalId =
      selectedGoalId && live.items?.goals.some((goal) => goal.id === selectedGoalId) ? selectedGoalId : undefined;
    void send(spoken, explicitGoalId ? { itemId: explicitGoalId } : {});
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
    const asked = pending?.depth || requestedDepthFromLine(draft);
    const explicitGoalId =
      selectedGoalId && items?.goals.some((goal) => goal.id === selectedGoalId) ? selectedGoalId : undefined;
    const fallbackItemId = pending?.intent === "wonder" ? undefined : explicitGoalId;
    void send(
      draft,
      pending
        ? {
            intent: pending.intent,
            itemId: pending.itemId || fallbackItemId,
            depth: pending.depth || asked || undefined,
          }
        : asked
          ? { intent: "deeper", ...(explicitGoalId ? { itemId: explicitGoalId } : {}), depth: asked }
          : explicitGoalId
            ? { itemId: explicitGoalId }
            : {},
    );
  }

  useEffect(() => {
    if (!reachLevel || busy || live.status === "completed") return;
    const mode = reachLevel.mode === "check" ? "check" : "coach";
    const key = `${live.id}:${reachLevel.goal.id}:${reachLevel.level}:${mode}:${live.revision ?? 0}`;
    if (reachFilled.current === key) return;
    reachFilled.current = key;
    onReachLevelHandled?.();
    if (mode === "check") {
      void send(checkLevelLine(reachLevel.label, reachLevel.goal.text), {
        intent: "check",
        itemId: reachLevel.goal.id,
        depth: reachLevel.level,
      });
      return;
    }
    void send(reachLevelLine(reachLevel.label, reachLevel.goal.text), {
      intent: "deeper",
      itemId: reachLevel.goal.id,
      depth: reachLevel.level,
    });
  }, [busy, live.id, live.revision, live.status, onReachLevelHandled, reachLevel]);

  useEffect(() => {
    if (!moveOn || busy || live.status === "completed") return;
    const key = `${live.id}:${moveOn.id}:${live.revision ?? 0}`;
    if (moveOnSent.current === key) return;
    moveOnSent.current = key;
    onMoveOnHandled?.();
    void send(`I want to move on to: ${moveOn.text}`, { intent: "move_on", itemId: moveOn.id });
  }, [busy, live.id, live.revision, live.status, moveOn, onMoveOnHandled]);

  useEffect(() => {
    if (!finishRequested) {
      finishSent.current = false;
      return;
    }
    if (busy || live.status === "completed" || !live.items?.ready_to_close) return;
    if (finishSent.current) return;
    finishSent.current = true;
    onFinishHandled?.();
    void finish();
  }, [busy, finishRequested, live.items?.ready_to_close, live.status, onFinishHandled]);

  const pendingText = pendingChildEcho(live.messages, pendingLine);
  const entries = lessonThread(live.messages, items?.notes ?? [], items?.last_check, items?.open_check, pendingText);
  const answeredCheck = items?.open_check ? null : answeredCheckCard(items?.last_check);
  const activeGoalId = effectiveActiveGoalId(items, selectedGoalId);
  const nextSteps = nextStepItems(items, selectedGoalId);
  const waiting = busy && !streamingReply && !live.needs_speech;
  const voiceOn = learnMode && !voiceSuspended;
  const lastMessageId = live.messages.at(-1)?.id ?? "";

  useLayoutEffect(() => {
    const node = lessonRef.current;
    if (!node) return;
    const scroller = node.querySelector<HTMLElement>(":scope > .il-lesson-scroll");
    const target =
      scroller && getComputedStyle(scroller).display !== "contents" ? scroller : node;
    target.scrollTop = target.scrollHeight;
  }, [lastMessageId, live.messages.length, waiting, pendingText, streamingReply, items?.open_check?.id, items?.notes?.length]);

  return (
    <div className="il-lesson" ref={lessonRef}>
      <div className="il-lesson-scroll">
      {speech.audioToast ? (
        <p className="banner" role="status">
          {speech.audioToast}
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
            <div key={entry.id} className={entry.role === "user" ? "il-child" : "il-tutor"}>
              {entry.role === "assistant" && voiceOn && speech.ttsAvailable ? (
                <ListenButton
                  id={`msg-${entry.id}`}
                  text={listenText(entry.content, entry.diagram)}
                  ttsAvailable={speech.ttsAvailable}
                  studentId={live.student_id}
                  courseId={live.course_id}
                  sessionId={live.id}
                  surface="lesson"
                  presetId={speech.voicePreset}
                  cacheScope={ITEM_VOICE_CACHE_SCOPE}
                  compact
                />
              ) : null}
              <p>{entry.content}</p>
              {entry.role === "assistant" ? (
                <LessonDiagram diagram={entry.diagram} cropOutlines={asCourseOutlines(live.map_outlines)} />
              ) : null}
            </div>
          ) : null,
        )}
        {items?.open_check && live.status !== "completed" && !items.finished ? (
          <div className="il-check-voice">
            <QuickCheckCard
              key={items.open_check.id}
              check={items.open_check}
              last={items.last_check}
              goals={items.goals}
              disabled={busy}
              forcedPick={checkPick}
              onPick={setCheckPick}
              onAnswer={(choiceIndex, sureness, text) =>
                void send(text, { checkId: items.open_check?.id, choiceIndex, sureness })
              }
              onDismiss={() => void send("Skip this check", { intent: "continue" })}
            />
            {voiceOn && speech.ttsAvailable ? (
              <ListenButton
                id={`check-${items.open_check.id}`}
                text={quickCheckSpeech(items.open_check.question, items.open_check.options)}
                ttsAvailable={speech.ttsAvailable}
                studentId={live.student_id}
                courseId={live.course_id}
                sessionId={live.id}
                surface="lesson"
                presetId={speech.voicePreset}
                cacheScope={ITEM_VOICE_CACHE_SCOPE}
                label="Read question"
              />
            ) : null}
          </div>
        ) : null}
        {streamingReply ? (
          <div className="il-tutor" aria-live="polite">
            <p>{streamingReply}</p>
          </div>
        ) : waiting || (live.needs_speech && busy) ? (
          <p className="il-tutor il-waiting" aria-live="polite">
            The tutor is thinking…
          </p>
        ) : null}
      </div>
      {items?.ready_to_close && live.status !== "completed" ? (
        <div className="il-finish-bar">
          <p>
            {items.pathway?.next_stretch
              ? `You hit the topic goal! Finish now or stretch to ${finishDepthLabel(items.pathway.next_stretch)}.`
              : "You hit the topic goal! You can finish this topic now."}
          </p>
        </div>
      ) : null}
      {items?.finished ? <TopicComplete items={items} courseHref={courseHref} /> : null}
      {error ? (
        <p className="banner" role="alert">
          {error}
        </p>
      ) : null}
      </div>
      {live.status !== "completed" && !live.needs_speech ? (
        <form className="il-composer" onSubmit={submit}>
          <label>
            Your answer
            <span className="il-composer-box">
              <textarea
                ref={answerRef}
                value={draft}
                onChange={(event) => {
                  tutorAudioManager.stop();
                  setCancelAutoSendSignal((n) => n + 1);
                  setDraft(event.target.value);
                  if (!event.target.value.trim() && !askOpen) setPending(null);
                }}
                onKeyDown={(event) => {
                  tutorAudioManager.stop();
                  setCancelAutoSendSignal((n) => n + 1);
                  if (event.key === "Enter" && !event.shiftKey) {
                    event.preventDefault();
                    event.currentTarget.form?.requestSubmit();
                  }
                }}
                onFocus={() => setCancelAutoSendSignal((n) => n + 1)}
                disabled={busy}
                placeholder={
                  askOpen ? (pending?.intent === "show" ? "What should I show?" : "What's your question?") : undefined
                }
              />
              {items ? (
                <ComposerPills
                  disabled={busy}
                  bigQuestion={items.big_question}
                  topicTitle={live.title}
                  curiosityPrompts={items.curiosity_prompts}
                  showMe={items.show_me}
                  goals={items.goals}
                  activeGoalId={activeGoalId}
                  nextSteps={items.open_check ? [] : nextSteps}
                  tutorButtons={items.buttons}
                  quizOpen={Boolean(items.open_check)}
                  canFinish={Boolean(items.ready_to_close)}
                  onFill={fillComposer}
                  onFinish={() => void finish()}
                  onNextStep={(step) =>
                    void send(step.prompt, {
                      intent: step.intent,
                      itemId: step.item_id,
                      depth: step.depth,
                    })
                  }
                />
              ) : null}
              <div className="il-composer-row">
                {voiceOn && speech.asrAvailable ? (
                  <VoiceComposerControls
                    asrAvailable={speech.asrAvailable}
                    studentId={live.student_id}
                    courseId={live.course_id}
                    sessionId={live.id}
                    surface="lesson"
                    disabled={busy}
                    handsFree={speech.handsFree}
                    onToggleHandsFree={speech.setHandsFree}
                    allowAutoSend
                    cancelSignal={cancelAutoSendSignal}
                    onTranscript={(spoken) => {
                      const base = draftValueRef.current.trim();
                      const merged = base ? `${base} ${spoken}` : spoken;
                      draftValueRef.current = merged;
                      setDraft(merged);
                      return merged;
                    }}
                    onAutoSend={(finalText) => {
                      handleSpoken(finalText);
                    }}
                    onNeedType={() => answerRef.current?.focus()}
                  />
                ) : null}
                <button type="submit" disabled={busy || !draft.trim()}>
                  Send
                </button>
              </div>
            </span>
          </label>
        </form>
      ) : null}
    </div>
  );
}
