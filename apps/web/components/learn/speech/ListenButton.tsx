"use client";

import { useSyncExternalStore } from "react";

import { PauseIcon, SpeakerIcon } from "@/components/learn/speech/SpeechIcons";
import { nextSpeechSpeed, tutorAudioManager } from "@/lib/audio-manager";
import type { SpeechSurface } from "@/components/learn/speech/useTutorSpeech";

export function ListenButton({
  id,
  text,
  ttsAvailable,
  studentId,
  courseId,
  sessionId,
  surface = "lesson",
  presetId,
  cacheScope = "ephemeral_turn",
  compact = false,
  label = "Listen",
}: {
  id: string;
  text: string;
  ttsAvailable: boolean;
  studentId?: string;
  courseId?: string;
  sessionId?: string;
  surface?: SpeechSurface;
  presetId?: string;
  cacheScope?: "shared_static" | "ephemeral_turn";
  compact?: boolean;
  label?: string;
}) {
  const snap = useSyncExternalStore(
    tutorAudioManager.subscribe,
    tutorAudioManager.getSnapshot,
    tutorAudioManager.getSnapshot,
  );

  if (!ttsAvailable || !text.trim()) return null;

  const isActive = snap.activeId === id;
  const isPlaying = isActive && snap.status === "playing";
  const isLoading = isActive && snap.status === "loading";

  function handleToggle() {
    void tutorAudioManager.play({
      id,
      text,
      studentId,
      courseId,
      sessionId,
      surface,
      presetId,
      speed: snap.speed,
      cacheScope,
      explicitUserIntent: true,
    });
  }

  function handleCycleSpeed() {
    const next = nextSpeechSpeed(snap.speed);
    tutorAudioManager.setSpeed(next);
    if (isPlaying || isLoading) {
      void tutorAudioManager.play({
        id,
        text,
        studentId,
        courseId,
        sessionId,
        surface,
        presetId,
        speed: next,
        cacheScope,
        explicitUserIntent: true,
      });
    }
  }

  const speedLabel = snap.speed === 1 ? "1x" : `${snap.speed}x`;

  return (
    <span className={`speech-listen-group${compact ? " is-compact" : ""}`}>
      <button
        type="button"
        className={`speech-listen-btn${isPlaying ? " is-playing" : ""}${isLoading ? " is-loading" : ""}`}
        data-testid="speech-listen-btn"
        aria-pressed={isPlaying}
        aria-label={isPlaying ? "Pause voice playback" : isLoading ? "Loading voice playback" : `${label} aloud`}
        onClick={handleToggle}
      >
        {isPlaying ? <PauseIcon size={13} /> : <SpeakerIcon size={14} />}
        <span>{isLoading ? "Loading…" : isPlaying ? "Pause" : label}</span>
      </button>
      {isActive ? (
        <button
          type="button"
          className="speech-speed-pill"
          data-testid="speech-speed-pill"
          aria-label={`Playback speed ${speedLabel}, tap to change`}
          onClick={handleCycleSpeed}
        >
          {speedLabel}
        </button>
      ) : null}
    </span>
  );
}
