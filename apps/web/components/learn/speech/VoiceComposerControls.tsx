"use client";

import { useEffect, useRef, useState } from "react";

import { CancelXIcon, HeadphonesIcon, MicIcon, StopSquareIcon } from "@/components/learn/speech/SpeechIcons";
import type { SpeechSurface } from "@/components/learn/speech/useTutorSpeech";
import { tutorAudioManager } from "@/lib/audio-manager";
import { pcmChunksToWavBlob } from "@/lib/wav-encoder";

const MAX_RECORD_SECONDS = 60;
const AUTO_SEND_MS = 1500;

function formatTimer(sec: number): string {
  const m = Math.floor(sec / 60);
  const s = sec % 60;
  return `${m}:${String(s).padStart(2, "0")}`;
}

export function VoiceComposerControls({
  asrAvailable,
  studentId,
  courseId,
  sessionId,
  surface = "lesson",
  disabled = false,
  handsFree = false,
  onToggleHandsFree,
  allowAutoSend = false,
  cancelSignal = 0,
  onTranscript,
  onAutoSend,
  onNeedType,
  compact = false,
}: {
  asrAvailable: boolean;
  studentId?: string;
  courseId?: string;
  sessionId?: string;
  surface?: SpeechSurface;
  disabled?: boolean;
  handsFree?: boolean;
  onToggleHandsFree?: (next: boolean) => void;
  allowAutoSend?: boolean;
  /** Increment whenever the learner types or focuses the textarea to cancel auto-send. */
  cancelSignal?: number;
  /** Receives transcribed text and returns the resulting merged draft text. */
  onTranscript: (text: string) => string;
  onAutoSend?: (finalText: string) => void;
  onNeedType?: () => void;
  compact?: boolean;
}) {
  const [phase, setPhase] = useState<"idle" | "recording" | "transcribing">("idle");
  const [elapsedSec, setElapsedSec] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [countdownText, setCountdownText] = useState<string | null>(null);
  const [countdownMsLeft, setCountdownMsLeft] = useState(0);

  const streamRef = useRef<MediaStream | null>(null);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const recordedChunksRef = useRef<Blob[]>([]);
  const pcmChunksRef = useRef<Float32Array[]>([]);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const processorRef = useRef<ScriptProcessorNode | null>(null);
  const startTimeRef = useRef<number>(0);
  const discardedRef = useRef<boolean>(false);
  const timerIntervalRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const autoSendTimeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const countdownIntervalRef = useRef<ReturnType<typeof setInterval> | null>(null);

  function clearCountdown() {
    if (autoSendTimeoutRef.current) {
      clearTimeout(autoSendTimeoutRef.current);
      autoSendTimeoutRef.current = null;
    }
    if (countdownIntervalRef.current) {
      clearInterval(countdownIntervalRef.current);
      countdownIntervalRef.current = null;
    }
    setCountdownText(null);
    setCountdownMsLeft(0);
  }

  function releaseHardwareMic() {
    if (timerIntervalRef.current) {
      clearInterval(timerIntervalRef.current);
      timerIntervalRef.current = null;
    }
    if (processorRef.current) {
      try {
        processorRef.current.disconnect();
      } catch {
        // ignore
      }
      processorRef.current = null;
    }
    if (audioCtxRef.current) {
      void audioCtxRef.current.close().catch(() => {});
      audioCtxRef.current = null;
    }
    if (streamRef.current) {
      for (const track of streamRef.current.getTracks()) {
        try {
          track.stop();
        } catch {
          // ignore
        }
      }
      streamRef.current = null;
    }
    recorderRef.current = null;
  }

  useEffect(() => {
    if (cancelSignal > 0) {
      clearCountdown();
    }
  }, [cancelSignal]);

  useEffect(() => {
    return () => {
      discardedRef.current = true;
      clearCountdown();
      releaseHardwareMic();
    };
  }, []);

  if (!asrAvailable || !studentId) return null;

  async function transcribeBlob(blob: Blob, durationMs: number) {
    setPhase("transcribing");
    setError(null);
    try {
      const ext = blob.type.includes("wav") ? "clip.wav" : blob.type.includes("ogg") ? "clip.ogg" : "clip.webm";
      const form = new FormData();
      form.set("audio", blob, ext);
      form.set("studentId", studentId || "");
      form.set("surface", surface);
      if (courseId) form.set("courseId", courseId);
      if (sessionId) form.set("sessionId", sessionId);
      form.set("durationMs", String(Math.max(100, Math.round(durationMs))));

      const res = await fetch("/api/kc/speech/asr", {
        method: "POST",
        body: form,
      });
      const data = (await res.json().catch(() => ({}))) as { text?: string; detail?: string };
      if (!res.ok) {
        throw new Error(data.detail || "Could not hear that clearly — try again or type your answer!");
      }
      const spoken = String(data.text || "").trim();
      if (!spoken) {
        setError("Didn't catch any words — try again or type your answer.");
        setPhase("idle");
        return;
      }

      const mergedDraft = onTranscript(spoken);
      setPhase("idle");

      // Hands-Free 1.5s cancelable auto-send countdown (never on BlindExamClient!)
      if (allowAutoSend && handsFree && onAutoSend && mergedDraft.trim()) {
        clearCountdown();
        setCountdownText(mergedDraft);
        setCountdownMsLeft(AUTO_SEND_MS);
        const startedAt = Date.now();
        countdownIntervalRef.current = setInterval(() => {
          const left = Math.max(0, AUTO_SEND_MS - (Date.now() - startedAt));
          setCountdownMsLeft(left);
        }, 100);
        autoSendTimeoutRef.current = setTimeout(() => {
          clearCountdown();
          onAutoSend(mergedDraft);
        }, AUTO_SEND_MS);
      }
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Voice typing had a hiccup — try typing below.");
      setPhase("idle");
    }
  }

  async function startRecording() {
    if (disabled || phase !== "idle") return;
    // Instant barge-in: stop active Tutor TTS immediately!
    tutorAudioManager.stop();
    clearCountdown();
    setError(null);
    discardedRef.current = false;

    if (typeof navigator === "undefined" || !navigator.mediaDevices?.getUserMedia) {
      setError("Microphone isn't available in this browser.");
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
          channelCount: 1,
        },
      });
      streamRef.current = stream;
      startTimeRef.current = Date.now();
      setElapsedSec(0);
      setPhase("recording");

      timerIntervalRef.current = setInterval(() => {
        const secs = Math.floor((Date.now() - startTimeRef.current) / 1000);
        setElapsedSec(secs);
        if (secs >= MAX_RECORD_SECONDS) {
          stopAndTranscribe();
        }
      }, 250);

      // Prefer native MediaRecorder (works seamlessly in Chromium/Firefox/Safari + Playwright fake media stream)
      if (typeof MediaRecorder !== "undefined") {
        const preferredTypes = ["audio/webm;codecs=opus", "audio/webm", "audio/ogg;codecs=opus", "audio/mp4"];
        const chosenType = preferredTypes.find((t) => MediaRecorder.isTypeSupported?.(t)) || "";
        const recorder = chosenType ? new MediaRecorder(stream, { mimeType: chosenType }) : new MediaRecorder(stream);
        recordedChunksRef.current = [];
        recorder.ondataavailable = (ev) => {
          if (ev.data && ev.data.size > 0) recordedChunksRef.current.push(ev.data);
        };
        recorder.onstop = () => {
          const durationMs = Date.now() - startTimeRef.current;
          const chunks = recordedChunksRef.current;
          const mime = recorder.mimeType || chosenType || "audio/webm";
          releaseHardwareMic();
          if (discardedRef.current) {
            setPhase("idle");
            return;
          }
          const blob = new Blob(chunks, { type: mime });
          if (blob.size === 0) {
            setError("Didn't catch any audio — try again.");
            setPhase("idle");
            return;
          }
          void transcribeBlob(blob, durationMs);
        };
        recorderRef.current = recorder;
        recorder.start(250);
        return;
      }

      // PCM WAV fallback for browsers without MediaRecorder
      const Ctor =
        window.AudioContext ||
        (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
      if (!Ctor) {
        releaseHardwareMic();
        setPhase("idle");
        setError("Microphone recording isn't supported here.");
        return;
      }
      const ctx = new Ctor();
      audioCtxRef.current = ctx;
      const source = ctx.createMediaStreamSource(stream);
      const processor = ctx.createScriptProcessor(4096, 1, 1);
      pcmChunksRef.current = [];
      processor.onaudioprocess = (ev) => {
        const input = ev.inputBuffer.getChannelData(0);
        pcmChunksRef.current.push(new Float32Array(input));
      };
      source.connect(processor);
      processor.connect(ctx.destination);
      processorRef.current = processor;
    } catch {
      releaseHardwareMic();
      setPhase("idle");
      setError("Allow microphone access in your browser to speak your answer.");
    }
  }

  function stopAndTranscribe() {
    if (phase !== "recording") return;
    discardedRef.current = false;
    if (recorderRef.current && recorderRef.current.state !== "inactive") {
      recorderRef.current.stop();
      return;
    }
    const durationMs = Date.now() - startTimeRef.current;
    const sampleRate = audioCtxRef.current?.sampleRate || 48000;
    const chunks = pcmChunksRef.current;
    releaseHardwareMic();
    const wavBlob = pcmChunksToWavBlob(chunks, sampleRate);
    void transcribeBlob(wavBlob, durationMs);
  }

  function cancelRecording() {
    discardedRef.current = true;
    if (recorderRef.current && recorderRef.current.state !== "inactive") {
      recorderRef.current.stop();
    } else {
      releaseHardwareMic();
      setPhase("idle");
    }
  }

  return (
    <div className={`speech-composer-controls${compact ? " is-compact" : ""}`} data-testid="speech-composer-controls">
      {phase === "idle" ? (
        <button
          type="button"
          className="speech-mic-btn"
          data-testid="speech-mic-btn"
          disabled={disabled}
          aria-label="Dictate by voice"
          title="Dictate by voice (up to 60s)"
          onClick={() => void startRecording()}
        >
          <MicIcon size={16} />
          {!compact ? <span>Speak</span> : null}
        </button>
      ) : null}

      {phase === "recording" ? (
        <span className="speech-recording-pill" role="status" data-testid="speech-recording-pill">
          <span className="speech-pulse-dot" aria-hidden="true" />
          <span className="speech-timer">
            {formatTimer(elapsedSec)} / 1:00
          </span>
          <button
            type="button"
            className="speech-stop-btn"
            data-testid="speech-stop-btn"
            onClick={stopAndTranscribe}
          >
            <StopSquareIcon size={12} />
            <span>Done</span>
          </button>
          <button
            type="button"
            className="speech-cancel-btn"
            data-testid="speech-cancel-recording-btn"
            aria-label="Cancel recording"
            onClick={cancelRecording}
          >
            <CancelXIcon size={13} />
          </button>
        </span>
      ) : null}

      {phase === "transcribing" ? (
        <span className="speech-transcribing-pill" role="status" data-testid="speech-transcribing-pill">
          Listening to your words…
        </span>
      ) : null}

      {countdownText !== null ? (
        <span className="speech-autosend-pill" role="status" data-testid="speech-autosend-countdown">
          <span>Sending in {(countdownMsLeft / 1000).toFixed(1)}s — Tap to edit</span>
          <button
            type="button"
            className="speech-cancel-btn"
            data-testid="speech-cancel-autosend-btn"
            onClick={clearCountdown}
          >
            Edit
          </button>
        </span>
      ) : null}

      {allowAutoSend && onToggleHandsFree && phase === "idle" ? (
        <button
          type="button"
          className={`speech-handsfree-btn${handsFree ? " is-active" : ""}`}
          data-testid="speech-handsfree-toggle"
          aria-pressed={handsFree}
          title="Hands-Free Voice Mode: auto-reads tutor replies and auto-sends after a 1.5s cancelable countdown"
          onClick={() => onToggleHandsFree(!handsFree)}
        >
          <HeadphonesIcon size={14} />
          <span>{handsFree ? "Hands-Free ON" : "Hands-Free"}</span>
        </button>
      ) : null}

      {error ? (
        <span className="speech-inline-error" role="alert">
          {error}{" "}
          <button type="button" className="speech-retry-btn" onClick={() => void startRecording()}>
            Try speaking again
          </button>{" "}
          <button
            type="button"
            className="speech-type-btn"
            onClick={() => {
              setError(null);
              onNeedType?.();
            }}
          >
            Type your answer
          </button>
        </span>
      ) : null}
    </div>
  );
}
