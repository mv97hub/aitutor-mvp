/** Singleton Tutor Audio Playback & Instant Barge-In Manager (Decisions D4, D8).
 *
 * Guarantees at most one TTS clip plays at a time, stops instantaneously when
 * the learner starts speaking or typing (barge-in), respects SoundToggleButton
 * for auto-play while honoring explicit user Listen taps, and shows a calm
 * non-blocking toast on outage (never robotic browser speechSynthesis).
 */

import { isSoundMuted } from "./learn-sound.ts";

export type AudioPlaybackStatus = "idle" | "loading" | "playing";

export type AudioManagerSnapshot = {
  activeId: string | null;
  status: AudioPlaybackStatus;
  speed: number;
  toast: string | null;
};

export type PlaySpeechRequest = {
  id: string;
  text: string;
  studentId?: string;
  courseId?: string;
  sessionId?: string;
  surface?: "lesson" | "warmup" | "placement" | "blind_exam";
  presetId?: string;
  speed?: number;
  cacheScope?: "shared_static" | "ephemeral_turn";
  explicitUserIntent?: boolean;
};

type Listener = () => void;

const SPEED_OPTIONS = [0.85, 1.0, 1.15] as const;

export function nextSpeechSpeed(current: number): number {
  const idx = SPEED_OPTIONS.findIndex((s) => Math.abs(s - current) < 0.03);
  if (idx < 0) return 1.0;
  return SPEED_OPTIONS[(idx + 1) % SPEED_OPTIONS.length];
}

export class TutorAudioManager {
  private activeId: string | null = null;
  private status: AudioPlaybackStatus = "idle";
  private speed = 1.0;
  private toast: string | null = null;
  private activeAudio: HTMLAudioElement | null = null;
  private activeUrl: string | null = null;
  private activeAbort: AbortController | null = null;
  private toastTimer: ReturnType<typeof setTimeout> | null = null;
  private activeWasAutoPlay = false;
  private listeners = new Set<Listener>();
  private snapshot: AudioManagerSnapshot = {
    activeId: null,
    status: "idle",
    speed: 1.0,
    toast: null,
  };

  constructor() {
    if (typeof window !== "undefined") {
      window.addEventListener("kinder-sound-change", ((event: Event) => {
        const muted = (event as CustomEvent<{ muted?: boolean }>).detail?.muted ?? isSoundMuted();
        if (muted && this.activeWasAutoPlay) {
          this.stop();
        }
      }) as EventListener);
    }
  }

  subscribe = (listener: Listener): (() => void) => {
    this.listeners.add(listener);
    return () => {
      this.listeners.delete(listener);
    };
  };

  getSnapshot = (): AudioManagerSnapshot => this.snapshot;

  private emit(): void {
    this.snapshot = {
      activeId: this.activeId,
      status: this.status,
      speed: this.speed,
      toast: this.toast,
    };
    for (const listener of this.listeners) {
      listener();
    }
  }

  setSpeed(nextSpeed: number): void {
    const clamped = Math.min(1.25, Math.max(0.75, Math.round(nextSpeed * 100) / 100));
    if (clamped === this.speed) return;
    this.speed = clamped;
    this.emit();
  }

  showToast(message: string, durationMs = 3200): void {
    if (this.toastTimer) clearTimeout(this.toastTimer);
    this.toast = message;
    this.emit();
    this.toastTimer = setTimeout(() => {
      this.toast = null;
      this.toastTimer = null;
      this.emit();
    }, durationMs);
  }

  /** Instant Barge-In: aborts in-flight fetch and pauses any playing audio immediately. */
  stop(): void {
    if (this.activeAbort) {
      this.activeAbort.abort();
      this.activeAbort = null;
    }
    if (this.activeAudio) {
      try {
        this.activeAudio.pause();
        this.activeAudio.currentTime = 0;
        this.activeAudio.src = "";
      } catch {
        // Ignore teardown errors
      }
      this.activeAudio = null;
    }
    if (this.activeUrl && typeof URL !== "undefined" && typeof URL.revokeObjectURL === "function") {
      try {
        URL.revokeObjectURL(this.activeUrl);
      } catch {
        // Ignore
      }
      this.activeUrl = null;
    }
    this.activeWasAutoPlay = false;
    if (this.activeId !== null || this.status !== "idle") {
      this.activeId = null;
      this.status = "idle";
      this.emit();
    }
  }

  async play(req: PlaySpeechRequest): Promise<boolean> {
    const text = req.text.trim();
    if (!text) return false;

    const explicit = req.explicitUserIntent === true;
    // Respect global sound mute on automatic playback; explicit user taps always play.
    if (!explicit && isSoundMuted()) {
      return false;
    }

    // Tapping the currently active Listen button acts as a clean Pause/Stop toggle.
    if (explicit && this.activeId === req.id && (this.status === "playing" || this.status === "loading")) {
      this.stop();
      return false;
    }

    this.stop();
    const controller = new AbortController();
    this.activeAbort = controller;
    this.activeId = req.id;
    this.status = "loading";
    this.activeWasAutoPlay = !explicit;
    const requestedSpeed = req.speed ?? this.speed;
    this.emit();

    try {
      const response = await fetch("/api/kc/speech/tts", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          text,
          studentId: req.studentId,
          courseId: req.courseId,
          sessionId: req.sessionId,
          surface: req.surface ?? "lesson",
          presetId: req.presetId,
          speed: requestedSpeed,
          cacheScope: req.cacheScope ?? "ephemeral_turn",
        }),
        signal: controller.signal,
      });

      if (controller.signal.aborted) return false;

      if (!response.ok) {
        let message = "Voice playback is temporarily resting — keep reading below!";
        try {
          const data = (await response.json()) as { detail?: string };
          if (data?.detail) message = data.detail;
        } catch {
          // Keep default calm toast
        }
        this.stop();
        if (explicit) {
          this.showToast(message);
        }
        return false;
      }

      const blob = await response.blob();
      if (controller.signal.aborted || blob.size === 0) {
        this.stop();
        return false;
      }

      if (typeof Audio === "undefined" || typeof URL === "undefined") {
        this.stop();
        return false;
      }

      const objectUrl = URL.createObjectURL(blob);
      const audio = new Audio(objectUrl);
      this.activeUrl = objectUrl;
      this.activeAudio = audio;

      audio.addEventListener("ended", () => {
        if (this.activeAudio === audio) {
          this.stop();
        }
      });
      audio.addEventListener("error", () => {
        if (this.activeAudio === audio) {
          this.stop();
          if (explicit) {
            this.showToast("Voice playback couldn't start — keep reading below!");
          }
        }
      });

      await audio.play();
      if (controller.signal.aborted || this.activeAudio !== audio) {
        try {
          audio.pause();
        } catch {
          // ignore
        }
        return false;
      }
      this.status = "playing";
      this.emit();
      return true;
    } catch (err: unknown) {
      if (controller.signal.aborted || (err instanceof DOMException && err.name === "AbortError")) {
        return false;
      }
      this.stop();
      // Browser autoplay policy blocked before user gesture -> silently stay ready for tap-to-listen
      if (explicit) {
        this.showToast("Voice playback is temporarily resting — keep reading below!");
      }
      return false;
    }
  }
}

export const tutorAudioManager = new TutorAudioManager();
