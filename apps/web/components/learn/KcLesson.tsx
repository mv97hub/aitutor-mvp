"use client";

import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";

import { ChoiceWidget } from "@/components/LessonBlocks";
import { LearnTutorAvatar } from "@/components/learn/art/KinderCharacters";
import { StageStimulusCard } from "@/components/learn/blocks/StageStimulusCard";
import { CheckFeedbackSheet } from "@/components/learn/celebrate/CheckFeedbackSheet";
import { StageCelebrationModal } from "@/components/learn/celebrate/StageCelebrationModal";
import { SkillEndCardView } from "@/components/learn/SkillEndCard";
import { ListenButton } from "@/components/learn/speech/ListenButton";
import { VoiceComposerControls } from "@/components/learn/speech/VoiceComposerControls";
import { useTutorSpeech } from "@/components/learn/speech/useTutorSpeech";
import type { TutorMood } from "@/components/learn/LearnQuestPanel";
import { TutorAvatar } from "@/components/TutorAvatar";
import { tutorAudioManager } from "@/lib/audio-manager";
import type { KcTutorSession } from "@/lib/kc";
import { committedButtons } from "@/lib/committed-actions";
import { goalStartActions } from "@/lib/kc-goal-start";
import { choiceShowing, lessonComposerVisible, quizFor } from "@/lib/learn-mobile";
import { fastTrackToastLabel, lessonThreadEntries, starBurst, trophyHomeHref, type HeldChoiceCard } from "@/lib/learn";
import { getTutorAvatarPreset } from "@/lib/tutor-avatars";
import type { TutorProfile } from "@/lib/types";

function isTyping(element: HTMLElement) {
  if (element.isContentEditable) return true;
  return element.tagName === "INPUT" || element.tagName === "TEXTAREA" || element.tagName === "SELECT";
}

export function KcLesson({
  session,
  model,
  activeTutor,
  learnMode = false,
  onActivity,
  nextTopic = null,
  homeHref = "/learn",
  topicCompleteStars = 0,
  topicStrength = "You finished this topic.",
  onOpenTopic,
  onReplyInFlight,
  courseDone = false,
  hideComposerWhileChoosing = false,
  coursePathHref,
}: {
  session: KcTutorSession;
  model: string;
  activeTutor: TutorProfile;
  learnMode?: boolean;
  onActivity?: (mood: TutorMood) => void;
  nextTopic?: { id: string; title: string } | null;
  homeHref?: string;
  topicCompleteStars?: number;
  topicStrength?: string;
  onOpenTopic?: (kcId: string) => void;
  onReplyInFlight?: (inFlight: boolean) => void;
  courseDone?: boolean;
  hideComposerWhileChoosing?: boolean;
  coursePathHref?: string;
}) {
  const router = useRouter();
  const routerRef = useRef(router);
  routerRef.current = router;
  const started = useRef("");
  const threadRef = useRef<HTMLDivElement>(null);
  const draftRef = useRef<HTMLTextAreaElement>(null);
  const sending = useRef(false);
  const awaitingReply = useRef(false);
  const [draft, setDraft] = useState("");
  const draftValueRef = useRef("");
  draftValueRef.current = draft;
  const [cancelAutoSendSignal, setCancelAutoSendSignal] = useState(0);
  const [speakError, setSpeakError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);
  const [speaking, setSpeaking] = useState(false);
  const [answering, setAnswering] = useState(false);
  const [replyError, setReplyError] = useState<string | null>(null);
  const [pendingLine, setPendingLine] = useState<{ text: string; priorMatches: number } | null>(null);
  const [held, setHeld] = useState<HeldChoiceCard[]>([]);
  const [burst, setBurst] = useState<{ award: number; firstTry: boolean; revealed: boolean } | null>(null);
  const [fastTrackToast, setFastTrackToast] = useState<string | null>(null);
  const [celebrationDismissed, setCelebrationDismissed] = useState(false);
  const seenBlocks = useRef<string[] | null>(null);
  const seenFastTrackCount = useRef<number | null>(null);
  const lastAutoPlayedId = useRef<string>("");
  const speech = useTutorSpeech({
    studentId: session.student_id,
    courseId: session.course_id,
    sessionId: session.id,
    surface: "lesson",
    enabled: learnMode,
  });
  const answerTurn = useRef<{ text: string; id: string } | null>(null);
  const speechTurns = useRef<Record<string, string>>({});
  const tutorFace = getTutorAvatarPreset(session.avatar_preset || activeTutor.avatar_preset);
  const anchor = [...session.messages].reverse().find((message) => message.role === "assistant");
  const quiz = session.choice ? quizFor(session.choice) : null;
  const echoedMatches = pendingLine
    ? session.messages.filter((message) => message.role === "user" && message.content === pendingLine.text).length
    : 0;
  const showPendingLine = pendingLine !== null && echoedMatches <= pendingLine.priorMatches;
  const liveChoice = quiz && anchor ? { anchorId: anchor.id, prompt: quiz.prompt, choices: quiz.choices } : null;
  const entries = lessonThreadEntries(
    session.messages,
    session.block_progress,
    session.total_blocks,
    held,
    showPendingLine && pendingLine ? pendingLine.text : null,
    liveChoice,
  );
  const choosing = choiceShowing({
    hasChoice: quiz !== null,
    status: session.status,
    needsSpeech: session.needs_speech,
    settled: entries.some(
      (entry) => entry.kind === "choice" && !entry.live && entry.card.anchorId === anchor?.id,
    ),
  });
  const latestMessageId = session.messages[session.messages.length - 1]?.id ?? "";
  const composerOpen = session.status !== "completed" && !session.needs_speech;
  const showComposer = lessonComposerVisible({
    status: session.status,
    needsSpeech: session.needs_speech,
    choosing,
    hideWhileChoosing: hideComposerWhileChoosing,
  });
  const goalActions = goalStartActions({
    status: session.status,
    needsSpeech: session.needs_speech,
    blockType: session.active_block_type,
    substep: session.active_substep,
    choosing,
  });
  const projected = committedButtons(session.actions);

  function focusDraft() {
    const field = draftRef.current;
    if (!field || field.disabled) return;
    field.focus({ preventScroll: true });
  }

  useEffect(() => {
    onReplyInFlight?.(speaking || answering || showPendingLine || session.needs_speech);
  }, [answering, onReplyInFlight, session.needs_speech, showPendingLine, speaking]);

  useLayoutEffect(() => {
    const node = threadRef.current;
    if (!node) return;
    node.scrollTop = node.scrollHeight;
  }, [latestMessageId, session.messages.length, pendingLine]);

  useEffect(() => {
    if (!composerOpen || choosing) return;
    const active = document.activeElement;
    if (active instanceof HTMLElement && active !== document.body && active !== draftRef.current && isTyping(active)) return;
    focusDraft();
  }, [composerOpen, choosing]);

  useEffect(() => {
    if (answering) {
      awaitingReply.current = true;
      return;
    }
    if (!awaitingReply.current) return;
    awaitingReply.current = false;
    const field = draftRef.current;
    if (!field || field.disabled) return;
    const active = document.activeElement;
    if (active instanceof HTMLElement && active !== field && active !== document.body && isTyping(active)) return;
    field.focus({ preventScroll: true });
  }, [answering]);

  useEffect(() => {
    if (!session.needs_speech) {
      setSpeaking(false);
      return;
    }
    // Message count is omitted: a new line must not abort the intro and start it again.
    const key = `${session.id}:${session.step}:${attempt}:${model}`;
    if (started.current === key) return;
    started.current = key;
    const speechKey = `${session.id}:${session.step}`;
    if (!speechTurns.current[speechKey]) speechTurns.current[speechKey] = crypto.randomUUID();
    const controller = new AbortController();
    let cancelled = false;
    setSpeaking(true);
    setSpeakError(null);
    void fetch("/api/kc/tutor/speak", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        sessionId: session.id,
        model,
        turnId: speechTurns.current[speechKey],
        revision: session.revision ?? 0,
      }),
      signal: controller.signal,
    })
      .then(async (response) => {
        if (!response.ok) {
          const text = (await response.text()).trim();
          throw new Error(text || "The tutor could not say this step.");
        }
        if (!cancelled) routerRef.current.refresh();
      })
      .catch((err: unknown) => {
        if (cancelled || (err instanceof DOMException && err.name === "AbortError")) return;
        setSpeakError(err instanceof Error ? err.message : "The tutor could not say this step.");
      })
      .finally(() => {
        if (!cancelled) setSpeaking(false);
      });
    return () => {
      cancelled = true;
      controller.abort();
      if (started.current === key) started.current = "";
    };
  }, [attempt, model, session.id, session.needs_speech, session.step]);

  useEffect(() => {
    if (!learnMode) return;
    const blocks = session.block_progress ?? [];
    if (seenBlocks.current === null) {
      seenBlocks.current = blocks.filter((block) => block.status === "completed").map((block) => block.id);
      return;
    }
    const result = starBurst(seenBlocks.current, blocks);
    seenBlocks.current = result.seen;
    if (result.award <= 0) return;
    setBurst({ award: result.award, firstTry: result.firstTry, revealed: result.revealed });
    const timer = window.setTimeout(() => setBurst(null), 2200);
    return () => window.clearTimeout(timer);
  }, [learnMode, session.block_progress]);

  useEffect(() => {
    if (!learnMode) return;
    const currentFt = session.fast_tracked_count ?? 0;
    if (seenFastTrackCount.current === null) {
      seenFastTrackCount.current = currentFt;
      return;
    }
    const delta = currentFt - seenFastTrackCount.current;
    seenFastTrackCount.current = currentFt;
    const label = fastTrackToastLabel(delta);
    if (!label) return;
    setFastTrackToast(label);
    const timer = window.setTimeout(() => setFastTrackToast(null), 3200);
    return () => window.clearTimeout(timer);
  }, [learnMode, session.fast_tracked_count]);

  useEffect(() => {
    if (!learnMode || !onActivity) return;
    if (speaking || answering) {
      onActivity("thinking");
      return;
    }
    if (burst?.firstTry) {
      onActivity("first_try");
      return;
    }
    const active = (session.block_progress ?? []).find((block) => block.status === "active");
    onActivity(active && (active.attempts ?? 0) > 0 ? "retry" : "ready");
  }, [answering, burst, learnMode, onActivity, session.block_progress, speaking]);

  useEffect(() => {
    return () => {
      tutorAudioManager.stop();
    };
  }, []);

  // Smart UDL Auto-Play & Hands-Free Auto-Play for newly arriving assistant replies
  useEffect(() => {
    if (!learnMode || !speech.ttsAvailable) return;
    if (!speech.autoPlayReplies && !speech.handsFree) return;
    const latestAssistant = [...session.messages].reverse().find((m) => m.role === "assistant");
    if (!latestAssistant || !latestAssistant.content.trim()) return;
    if (lastAutoPlayedId.current === latestAssistant.id) return;
    lastAutoPlayedId.current = latestAssistant.id;
    const isOpening = session.messages.filter((m) => m.role === "assistant").length === 1;
    void tutorAudioManager.play({
      id: `msg-${latestAssistant.id}`,
      text: latestAssistant.content,
      studentId: session.student_id,
      courseId: session.course_id,
      sessionId: session.id,
      surface: "lesson",
      presetId: speech.voicePreset,
      speed: speech.speed,
      cacheScope: isOpening ? "shared_static" : "ephemeral_turn",
      explicitUserIntent: false,
    });
  }, [
    learnMode,
    session.course_id,
    session.id,
    session.messages,
    session.student_id,
    speech.autoPlayReplies,
    speech.handsFree,
    speech.speed,
    speech.ttsAvailable,
    speech.voicePreset,
  ]);

  async function sendAnswer(answer: string, options?: { echo?: boolean; choiceAnchorId?: string }) {
    const cleaned = answer.trim();
    if (!cleaned || sending.current) return;
    tutorAudioManager.stop();
    setCancelAutoSendSignal((n) => n + 1);
    const priorMatches = session.messages.filter((message) => message.role === "user" && message.content === cleaned).length;
    const turnId = answerTurn.current?.text === cleaned ? answerTurn.current.id : crypto.randomUUID();
    answerTurn.current = { text: cleaned, id: turnId };
    sending.current = true;
    setAnswering(true);
    setReplyError(null);
    if (options?.echo === false) setPendingLine(null);
    else setPendingLine({ text: cleaned, priorMatches });
    setDraft("");
    focusDraft();
    try {
      const response = await fetch("/api/kc/tutor/answer", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          sessionId: session.id,
          answer: cleaned,
          model,
          turnId,
          revision: session.revision ?? 0,
        }),
      });
      if (!response.ok) {
        const text = (await response.text()).trim();
        throw new Error(text || "The tutor could not answer.");
      }
      answerTurn.current = null;
      router.refresh();
    } catch (err: unknown) {
      if (options?.choiceAnchorId) {
        const anchorId = options.choiceAnchorId;
        setHeld((current) => current.filter((card) => card.anchorId !== anchorId));
      }
      setPendingLine(null);
      setDraft((current) => (current.trim() ? current : cleaned));
      setReplyError(err instanceof Error ? err.message : "The tutor could not answer.");
    } finally {
      sending.current = false;
      setAnswering(false);
    }
  }

  return (
    <div className="kc-lesson">
      {fastTrackToast ? (
        <p className="learn-star-burst dfa-fast-track-toast" role="status">
          {fastTrackToast}
        </p>
      ) : null}
      {burst ? (
        <p className="learn-star-burst" role="status">
          +{burst.award} ★
          {burst.firstTry ? " · first try" : ""}
          {burst.revealed && !burst.firstTry ? " · Guided Walkthrough Complete" : ""}
        </p>
      ) : null}
      {speech.audioToast ? (
        <p className="speech-toast" role="status" data-testid="speech-toast">
          {speech.audioToast}
        </p>
      ) : null}
      <div ref={threadRef} className="ds-scroll" role="log" aria-live="polite" aria-relevant="additions">
        <div className="ds-column">
          {learnMode && (session.completed_blocks ?? 0) === 0 && session.status !== "completed" ? (
            <article className="learn-topic-banner">
              <LearnTutorAvatar
                preset={session.avatar_preset || activeTutor.avatar_preset}
                avatarUrl={session.avatar_url ?? activeTutor.avatar_url}
                name={session.tutor_name || activeTutor.name}
                size="md"
                mood="curious"
              />
              <div>
                <strong>
                  {(session.tutor_name || activeTutor.name || "Kinder") === "Default"
                    ? "Kinder"
                    : session.tutor_name || activeTutor.name || "Kinder"}{" "}
                  is ready
                </strong>
                <p>Let&apos;s explore {session.title}, one step at a time.</p>
              </div>
            </article>
          ) : null}
          {learnMode && session.status === "in_progress" && session.active_block_card ? (
            <StageStimulusCard
              card={session.active_block_card}
              busy={answering}
              draftText={draft}
              speech={
                speech.ttsAvailable
                  ? {
                      ttsAvailable: speech.ttsAvailable,
                      studentId: session.student_id,
                      courseId: session.course_id,
                      sessionId: session.id,
                      voicePreset: speech.voicePreset,
                    }
                  : undefined
              }
              onQuickSubmit={(text) => void sendAnswer(text)}
              onInsertStarter={(starter) => {
                setDraft((prev) => (prev.trim() ? `${prev.trim()} ${starter}` : starter));
                focusDraft();
              }}
            />
          ) : null}
          {entries.map((entry) => {
            if (entry.kind === "chip") {
              return (
                <div key={`chip-${entry.id}`} className="kc-step-divider">
                  <span>{entry.text}</span>
                </div>
              );
            }
            if (entry.kind === "echo") {
              return (
                <div key="pending-line" className="bubble user">
                  <p>{entry.content}</p>
                </div>
              );
            }
            if (entry.kind === "choice") {
              const card = entry.card;
              const cardQuiz = { type: "single" as const, prompt: card.prompt, choices: card.choices, explain: false };
              return (
                <article
                  key={`choice-${card.anchorId}`}
                  className="bubble assistant widget-message"
                  aria-label={entry.live ? "Choose an answer" : "Your choice"}
                >
                  <ChoiceWidget
                    quiz={cardQuiz}
                    busy={answering}
                    settled={entry.live ? null : { ids: card.selectedIds, note: card.note }}
                    onSubmit={(choice, explanation, transcript) => {
                      if (!entry.live) return;
                      const ids = Array.isArray(choice) ? choice : [choice];
                      setHeld((current) =>
                        current.some((item) => item.anchorId === card.anchorId)
                          ? current
                          : [
                              ...current,
                              {
                                anchorId: card.anchorId,
                                prompt: card.prompt,
                                choices: card.choices,
                                selectedIds: ids,
                                note: explanation,
                              },
                            ],
                      );
                      void sendAnswer(transcript, { echo: false, choiceAnchorId: card.anchorId });
                    }}
                  />
                </article>
              );
            }
            const message = session.messages.find((item) => item.id === entry.id);
            if (!message) return null;
            return (
              <div
                key={message.id}
                className={`bubble ${message.role === "user" ? "user" : "assistant"}${learnMode && message.role === "assistant" ? " learn-tutor-bubble" : ""}`}
                style={learnMode && message.role === "assistant" ? { borderColor: tutorFace.fg } : undefined}
              >
                {message.role === "assistant" ? (
                  <div className="bubble-tutor-head">
                    {learnMode ? (
                      <LearnTutorAvatar
                        preset={session.avatar_preset || activeTutor.avatar_preset}
                        avatarUrl={session.avatar_url ?? activeTutor.avatar_url}
                        name={session.tutor_name || activeTutor.name || "Kinder"}
                        size="sm"
                      />
                    ) : (
                      <TutorAvatar
                        preset={session.avatar_preset || activeTutor.avatar_preset}
                        avatarUrl={session.avatar_url ?? activeTutor.avatar_url}
                        name={session.tutor_name || activeTutor.name || "Default"}
                        size="sm"
                      />
                    )}
                    <strong className="bubble-tutor-name">
                      {learnMode && (session.tutor_name || activeTutor.name || "Default") === "Default"
                        ? "Kinder"
                        : session.tutor_name || activeTutor.name || "Default"}
                    </strong>
                    {learnMode && speech.ttsAvailable ? (
                      <ListenButton
                        id={`msg-${message.id}`}
                        text={message.content}
                        ttsAvailable={speech.ttsAvailable}
                        studentId={session.student_id}
                        courseId={session.course_id}
                        sessionId={session.id}
                        surface="lesson"
                        presetId={speech.voicePreset}
                        cacheScope={session.messages[0]?.id === message.id ? "shared_static" : "ephemeral_turn"}
                        compact
                      />
                    ) : null}
                  </div>
                ) : null}
                <p>{message.content}</p>
              </div>
            );
          })}
          {learnMode && session.status === "completed" ? (
            <article className="learn-next-card">
              <p>Topic complete! · ★ {topicCompleteStars}</p>
              <p>{topicStrength}</p>
              <SkillEndCardView endCard={session.end_card} />
              {nextTopic ? (
                <button type="button" className="learn-btn primary" onClick={() => onOpenTopic?.(nextTopic.id)}>
                  Continue to Next Topic → {nextTopic.title}
                </button>
              ) : courseDone ? (
                <a className="learn-btn primary" href={trophyHomeHref(homeHref, session.course_id)}>
                  Course complete! View my trophy card →
                </a>
              ) : coursePathHref ? (
                <a className="learn-btn primary" href={coursePathHref}>
                  Back to Winding Path →
                </a>
              ) : (
                <p>The next topic opens when this one is finished.</p>
              )}
            </article>
          ) : null}
          {learnMode && session.status === "completed" && !celebrationDismissed ? (
            <StageCelebrationModal
              session={session}
              starsEarned={topicCompleteStars}
              strengthNote={topicStrength}
              coursePathHref={coursePathHref}
              nextTopic={nextTopic}
              courseDone={courseDone}
              trophyHref={trophyHomeHref(homeHref, session.course_id)}
              onOpenNextTopic={onOpenTopic}
              onClose={() => setCelebrationDismissed(true)}
            />
          ) : null}
          {!learnMode && session.status === "completed" ? <SkillEndCardView endCard={session.end_card} /> : null}
        </div>
      </div>
      {speaking || answering ? <p className="ds-typing">{learnMode ? "Tutor is thinking…" : "Tutor is writing…"}</p> : null}
      {speakError ? (
        <div className="banner" role="alert">
          <p>{speakError}</p>
          <button type="button" className="ghost" onClick={() => setAttempt((value) => value + 1)}>
            Try again
          </button>
        </div>
      ) : null}
      {replyError ? (
        <div className="banner" role="alert">
          <p>{replyError}</p>
        </div>
      ) : null}
      {projected === null && goalActions.length > 0 ? (
        <div className="kc-explain-chips">
          {goalActions.map((label) => (
            <button key={label} type="button" onClick={() => void sendAnswer(label)}>
              {label}
            </button>
          ))}
        </div>
      ) : null}
      {projected === null && composerOpen && session.active_block_type === "explanation" && !choosing ? (
        <div className="kc-explain-chips">
          {session.active_substep === "summary_check" ? (
            <button type="button" onClick={() => void sendAnswer("No final questions — let's continue!")}>
              No final questions — let&apos;s continue!
            </button>
          ) : (
            <>
              <button type="button" onClick={() => void sendAnswer("Tell me more")}>
                Tell me more
              </button>
              <button type="button" onClick={() => void sendAnswer("Got it - move on")}>
                Got it - move on
              </button>
            </>
          )}
        </div>
      ) : null}
      {projected !== null && projected.length > 0 ? (
        <div className="kc-explain-chips">
          {projected.map((label) => (
            <button key={label} type="button" onClick={() => void sendAnswer(label)}>
              {label}
            </button>
          ))}
        </div>
      ) : null}
      {learnMode && (burst || fastTrackToast) ? (
        <CheckFeedbackSheet
          award={burst?.award ?? 10}
          firstTry={burst?.firstTry ?? true}
          revealed={burst?.revealed ?? false}
          fastTrackMessage={fastTrackToast}
          onContinue={() => {
            setBurst(null);
            setFastTrackToast(null);
            focusDraft();
          }}
          onAskFollowUp={
            composerOpen
              ? () => {
                  setBurst(null);
                  setFastTrackToast(null);
                  setDraft((prev) => prev || "Can you tell me a bit more about ");
                  focusDraft();
                }
              : undefined
          }
        />
      ) : null}
      {showComposer ? (
        <form
          className="ds-composer-seat"
          onSubmit={(event) => {
            event.preventDefault();
            if (choosing || sending.current) return;
            void sendAnswer(draft);
          }}
        >
          <div className="ds-card">
            <textarea
              ref={draftRef}
              className="ds-draft"
              name="answer"
              rows={1}
              value={draft}
              required={!choosing}
              placeholder={choosing ? "Choose an answer above" : "Message"}
              aria-label="Your answer"
              disabled={choosing}
              maxLength={2000}
              onFocus={() => setCancelAutoSendSignal((n) => n + 1)}
              onChange={(event) => {
                tutorAudioManager.stop();
                setCancelAutoSendSignal((n) => n + 1);
                setDraft(event.target.value);
              }}
              onKeyDown={(event) => {
                tutorAudioManager.stop();
                setCancelAutoSendSignal((n) => n + 1);
                if (event.key === "Enter" && !event.shiftKey) {
                  event.preventDefault();
                  if (!choosing) event.currentTarget.form?.requestSubmit();
                }
              }}
            />
            <div className="ds-card-row">
              {learnMode && speech.asrAvailable ? (
                <VoiceComposerControls
                  asrAvailable={speech.asrAvailable}
                  studentId={session.student_id}
                  courseId={session.course_id}
                  sessionId={session.id}
                  surface="lesson"
                  disabled={choosing || answering}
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
                    void sendAnswer(finalText);
                  }}
                />
              ) : null}
              <button className="ds-send" type="submit" aria-label="Send" disabled={choosing || answering || draft.trim().length === 0}>
                ↑
              </button>
            </div>
          </div>
        </form>
      ) : null}
    </div>
  );
}
