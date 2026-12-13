"use client";

import { useEffect, useState, useSyncExternalStore } from "react";

import { api } from "@/lib/api";
import { tutorAudioManager } from "@/lib/audio-manager";
import { isEmbeddedKinderDesktop } from "@/lib/speech-capabilities";

export type SpeechSurface = "lesson" | "warmup" | "placement" | "blind_exam";

export type SpeechContextPayload = {
  speech_mode: "two_way" | "listen_only" | "off";
  locked_by_course?: boolean;
  tts_enabled: boolean;
  asr_enabled: boolean;
  auto_play_replies: boolean;
  tts_speed: number;
  voice_preset: string;
  context_hint?: string;
};

export type TutorSpeechState = {
  embeddedDesktop: boolean;
  loaded: boolean;
  speechMode: "two_way" | "listen_only" | "off";
  ttsAvailable: boolean;
  asrAvailable: boolean;
  autoPlayReplies: boolean;
  voicePreset: string;
  speed: number;
  setSpeed: (next: number) => void;
  handsFree: boolean;
  setHandsFree: (next: boolean) => void;
  audioToast: string | null;
};

const HANDS_FREE_KEY = "kinder_tutor_hands_free";

export function useTutorSpeech({
  studentId,
  courseId,
  sessionId,
  surface = "lesson",
  enabled = true,
}: {
  studentId?: string;
  courseId?: string;
  sessionId?: string;
  surface?: SpeechSurface;
  enabled?: boolean;
}): TutorSpeechState {
  const [embeddedDesktop, setEmbeddedDesktop] = useState(true);
  const [loaded, setLoaded] = useState(false);
  const [policy, setPolicy] = useState<SpeechContextPayload>({
    speech_mode: "two_way",
    tts_enabled: false,
    asr_enabled: false,
    auto_play_replies: false,
    tts_speed: 1.0,
    voice_preset: "warm_coach",
  });
  const [handsFree, setHandsFreeState] = useState(false);

  const audioSnap = useSyncExternalStore(
    tutorAudioManager.subscribe,
    tutorAudioManager.getSnapshot,
    tutorAudioManager.getSnapshot,
  );

  useEffect(() => {
    const embedded = isEmbeddedKinderDesktop();
    setEmbeddedDesktop(embedded);
    if (embedded || !enabled || !studentId) {
      setLoaded(true);
      return;
    }

    try {
      if (window.sessionStorage.getItem(HANDS_FREE_KEY) === "1") {
        setHandsFreeState(true);
      }
    } catch {
      // Ignore storage access restrictions
    }

    let cancelled = false;
    const qs = new URLSearchParams({ student_id: studentId, surface });
    if (courseId) qs.set("course_id", courseId);
    if (sessionId) qs.set("session_id", sessionId);

    void api<SpeechContextPayload>(`/kc/speech/context?${qs.toString()}`)
      .then((res) => {
        if (cancelled) return;
        setPolicy(res);
        if (typeof res.tts_speed === "number" && Number.isFinite(res.tts_speed)) {
          tutorAudioManager.setSpeed(res.tts_speed);
        }
        if (!res.asr_enabled) {
          setHandsFreeState(false);
        }
      })
      .catch(() => {
        if (cancelled) return;
        // Fail closed when parent speech policy cannot be verified so disabled mic/audio never flashes open.
        setPolicy((prev) => ({
          ...prev,
          tts_enabled: false,
          asr_enabled: false,
          auto_play_replies: false,
        }));
      })
      .finally(() => {
        if (!cancelled) setLoaded(true);
      });

    return () => {
      cancelled = true;
    };
  }, [courseId, enabled, sessionId, studentId, surface]);

  function setHandsFree(next: boolean) {
    setHandsFreeState(next);
    try {
      window.sessionStorage.setItem(HANDS_FREE_KEY, next ? "1" : "0");
    } catch {
      // ignore
    }
    if (!next) {
      tutorAudioManager.stop();
    }
  }

  const active = enabled && !embeddedDesktop && loaded;
  return {
    embeddedDesktop,
    loaded,
    speechMode: policy.speech_mode,
    ttsAvailable: active && policy.tts_enabled,
    asrAvailable: active && policy.asr_enabled,
    autoPlayReplies: active && policy.tts_enabled && policy.auto_play_replies,
    voicePreset: policy.voice_preset || "warm_coach",
    speed: audioSnap.speed,
    setSpeed: (next) => tutorAudioManager.setSpeed(next),
    handsFree: active && policy.asr_enabled && handsFree,
    setHandsFree,
    audioToast: audioSnap.toast,
  };
}
