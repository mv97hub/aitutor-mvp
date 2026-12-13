"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";

import { BoltIcon } from "@/components/learn/art/KinderIcons";
import { ListenButton } from "@/components/learn/speech/ListenButton";
import { VoiceComposerControls } from "@/components/learn/speech/VoiceComposerControls";
import { useTutorSpeech } from "@/components/learn/speech/useTutorSpeech";
import { api } from "@/lib/api";
import { tutorAudioManager } from "@/lib/audio-manager";
import { retentionPercent } from "@/lib/f5-placement";
import type { KcWarmupItem, KcWarmupSubmitResponse } from "@/lib/kc";
import { advanceWarmupIndex } from "@/lib/learn";
import { playCorrect, playRetry, playTap } from "@/lib/learn-sound";

export function MemoryWarmupCard({
  studentId,
  courseId,
  warmups,
  defaultExpanded = false,
  onAllComplete,
}: {
  studentId: string;
  courseId: string;
  warmups: KcWarmupItem[];
  defaultExpanded?: boolean;
  onAllComplete?: () => void;
}) {
  const router = useRouter();
  const [expanded, setExpanded] = useState(defaultExpanded);
  const [currentIndex, setCurrentIndex] = useState(0);
  const [answer, setAnswer] = useState("");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<KcWarmupSubmitResponse | null>(null);
  const [allDone, setAllDone] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const speech = useTutorSpeech({
    studentId,
    courseId,
    surface: "warmup",
  });

  useEffect(() => {
    return () => {
      tutorAudioManager.stop();
    };
  }, []);

  if (!warmups.length) return null;
  const safeIndex = Math.min(currentIndex, warmups.length - 1);
  const active = warmups[safeIndex];
  const multiLabel = warmups.length > 1 ? `Warmup ${safeIndex + 1} of ${warmups.length}` : "Quick 2-min memory boost";

  async function submit(payload: { choice_id?: string; answer?: string }) {
    if (busy || !active) return;
    tutorAudioManager.stop();
    setBusy(true);
    setError(null);
    try {
      const res = await api<KcWarmupSubmitResponse>(
        `/kc/tutor/courses/${courseId}/warmups/${active.kc_id}/submit`,
        {
          method: "POST",
          body: JSON.stringify({ student_id: studentId, ...payload }),
        },
      );
      setResult(res);
      setAnswer("");
      if (res.passed) {
        playCorrect();
      } else {
        playRetry();
      }
      if (res.passed && warmups.length === 1) {
        setAllDone(true);
        router.refresh();
        onAllComplete?.();
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not check that warmup.");
    } finally {
      setBusy(false);
    }
  }

  function nextWarmup() {
    tutorAudioManager.stop();
    const step = advanceWarmupIndex(warmups.length, safeIndex);
    setResult(null);
    setError(null);
    setAnswer("");
    if (step.allDone) {
      setAllDone(true);
      router.refresh();
      onAllComplete?.();
      return;
    }
    setCurrentIndex(step.nextIndex);
    setExpanded(true);
  }

  return (
    <article className="learn-warmup-card" aria-label="Quick memory boost">
      <div className="learn-warmup-head">
        <div>
          <p className="eyebrow">{multiLabel}</p>
          <strong>{active.title}</strong>
        </div>
        <span className="learn-warmup-pill">
          {result?.passed ? "100% recharged" : `${retentionPercent(active)}% fresh`}
        </span>
      </div>

      {!expanded && !result && !allDone ? (
        <div className="learn-warmup-intro">
          <p className="learn-quiet">
            It&apos;s been a little while since you practiced this.{" "}
            {warmups.length > 1
              ? `${warmups.length} quick recalls keep your memory locked in!`
              : "One quick recall keeps it locked in!"}
          </p>
          <button
            type="button"
            className="learn-btn primary"
            onClick={() => {
              playTap();
              setExpanded(true);
            }}
          >
            {warmups.length > 1 ? `Start ${warmups.length} memory boosts` : "Do 2-min boost"}
          </button>
        </div>
      ) : null}

      {expanded && !result && !allDone ? (
        <div className="learn-warmup-body">
          {speech.audioToast ? (
            <p className="speech-toast" role="status" data-testid="speech-toast">
              {speech.audioToast}
            </p>
          ) : null}
          <div className="speech-prompt-row">
            <p className="learn-warmup-prompt">{active.prompt}</p>
            <ListenButton
              id={`warmup-${active.kc_id}-${safeIndex}`}
              text={active.prompt}
              ttsAvailable={speech.ttsAvailable}
              studentId={studentId}
              courseId={courseId}
              surface="warmup"
              presetId={speech.voicePreset}
              cacheScope="shared_static"
              compact
            />
          </div>
          {error ? (
            <p className="learn-warmup-error" role="alert">
              {error}
            </p>
          ) : null}
          {active.input_mode === "choice" && active.choices.length > 0 ? (
            <div className="learn-placement-choices">
              {active.choices.map((choice) => (
                <button
                  key={choice.id}
                  type="button"
                  className="learn-placement-choice"
                  disabled={busy}
                  onClick={() => void submit({ choice_id: choice.id })}
                >
                  {choice.text}
                </button>
              ))}
            </div>
          ) : (
            <form
              className="learn-warmup-form"
              onSubmit={(event) => {
                event.preventDefault();
                if (!answer.trim()) return;
                void submit({ answer: answer.trim() });
              }}
            >
              <input
                type="text"
                value={answer}
                onChange={(event) => {
                  tutorAudioManager.stop();
                  setAnswer(event.target.value);
                }}
                placeholder="Type what you remember…"
                disabled={busy}
              />
              <VoiceComposerControls
                asrAvailable={speech.asrAvailable}
                studentId={studentId}
                courseId={courseId}
                surface="warmup"
                disabled={busy}
                allowAutoSend={false}
                compact
                onTranscript={(spoken) => {
                  const trimmed = spoken.trim();
                  if (!trimmed) return answer;
                  const next = answer.trim() ? `${answer.trimEnd()} ${trimmed}` : trimmed;
                  setAnswer(next);
                  return next;
                }}
              />
              <button type="submit" className="learn-btn primary" disabled={busy || !answer.trim()}>
                {busy ? "Checking…" : "Check"}
              </button>
            </form>
          )}
        </div>
      ) : null}

      {result ? (
        <div className="learn-warmup-result">
          <div className="speech-prompt-row">
            <p className="dfa-inline-eyebrow">
              {result.passed ? <BoltIcon size={16} /> : null}
              <span>
                {result.passed ? "Memory recharged to 100%! " : ""}
                {result.feedback}
              </span>
            </p>
            {result.feedback ? (
              <ListenButton
                id={`warmup-feedback-${active.kc_id}-${safeIndex}`}
                text={result.feedback}
                ttsAvailable={speech.ttsAvailable}
                studentId={studentId}
                courseId={courseId}
                surface="warmup"
                presetId={speech.voicePreset}
                cacheScope="ephemeral_turn"
                compact
              />
            ) : null}
          </div>
          {!result.passed ? (
            <button
              type="button"
              className="learn-btn"
              onClick={() => {
                setResult(null);
                setExpanded(true);
              }}
            >
              Try once more
            </button>
          ) : !allDone && safeIndex + 1 < warmups.length ? (
            <button type="button" className="learn-btn primary" onClick={nextWarmup}>
              Next warmup ({safeIndex + 2} of {warmups.length}) →
            </button>
          ) : null}
        </div>
      ) : null}
    </article>
  );
}
