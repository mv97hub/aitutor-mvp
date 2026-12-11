/** Subtle synthesized Web Audio tactile chimes for the child learning experience.
 *
 * Zero external audio assets; safe no-op during SSR, Node unit tests, muted state,
 * or when `prefers-reduced-motion: reduce` is enabled.
 */

const STORAGE_KEY = "kinder_learn_sound_muted";

let sharedCtx: AudioContext | null = null;
let fallbackMuted = false;

export function isSoundMuted(): boolean {
  if (typeof window === "undefined") return fallbackMuted;
  try {
    return window.localStorage.getItem(STORAGE_KEY) === "1";
  } catch {
    return fallbackMuted;
  }
}

export function setSoundMuted(muted: boolean): void {
  fallbackMuted = muted;
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(STORAGE_KEY, muted ? "1" : "0");
    window.dispatchEvent(new CustomEvent("kinder-sound-change", { detail: { muted } }));
  } catch {
    // Ignore storage quota / private-mode restrictions.
  }
}

export function toggleSoundMuted(): boolean {
  const next = !isSoundMuted();
  setSoundMuted(next);
  if (!next) {
    playTap();
  }
  return next;
}

function reducedMotionEnabled(): boolean {
  if (typeof window === "undefined" || typeof window.matchMedia !== "function") return false;
  try {
    return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  } catch {
    return false;
  }
}

function getAudioContext(): AudioContext | null {
  if (typeof window === "undefined" || isSoundMuted() || reducedMotionEnabled()) return null;
  const Ctor =
    window.AudioContext ||
    (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
  if (!Ctor) return null;
  try {
    if (!sharedCtx) sharedCtx = new Ctor();
    if (sharedCtx.state === "suspended") {
      void sharedCtx.resume().catch(() => {});
    }
    return sharedCtx;
  } catch {
    return null;
  }
}

type NoteSpec = {
  freq: number;
  start: number;
  duration: number;
  gain?: number;
  type?: OscillatorType;
  slideTo?: number;
};

function scheduleNotes(notes: NoteSpec[]): void {
  const ctx = getAudioContext();
  if (!ctx) return;
  const now = ctx.currentTime;
  for (const note of notes) {
    try {
      const osc = ctx.createOscillator();
      const env = ctx.createGain();
      osc.type = note.type ?? "triangle";
      osc.frequency.setValueAtTime(note.freq, now + note.start);
      if (note.slideTo) {
        osc.frequency.exponentialRampToValueAtTime(note.slideTo, now + note.start + note.duration);
      }
      const peak = note.gain ?? 0.09;
      env.gain.setValueAtTime(0.0001, now + note.start);
      env.gain.exponentialRampToValueAtTime(peak, now + note.start + 0.012);
      env.gain.exponentialRampToValueAtTime(0.0001, now + note.start + note.duration);
      osc.connect(env);
      env.connect(ctx.destination);
      osc.start(now + note.start);
      osc.stop(now + note.start + note.duration + 0.02);
    } catch {
      // Never block UI on audio errors.
    }
  }
}

/** Crisp soft marimba pop on stepping stones and 3D buttons. */
export function playTap(): void {
  scheduleNotes([
    { freq: 480, slideTo: 620, start: 0, duration: 0.055, gain: 0.06, type: "sine" },
  ]);
}

/** Warm Duolingo-style ascending chime on correct answers & checks. */
export function playCorrect(): void {
  scheduleNotes([
    { freq: 523.25, start: 0, duration: 0.14, gain: 0.085, type: "triangle" }, // C5
    { freq: 659.25, start: 0.08, duration: 0.16, gain: 0.09, type: "triangle" }, // E5
    { freq: 783.99, start: 0.16, duration: 0.24, gain: 0.085, type: "sine" }, // G5
  ]);
}

/** Gentle low wooden marimba nudge on retry (never a harsh buzzer). */
export function playRetry(): void {
  scheduleNotes([
    { freq: 310, slideTo: 245, start: 0, duration: 0.12, gain: 0.07, type: "sine" },
    { freq: 235, start: 0.09, duration: 0.13, gain: 0.055, type: "sine" },
  ]);
}

/** Bright joyful ascending fanfare on stage complete or Overnight Chest unlock. */
export function playCelebration(): void {
  scheduleNotes([
    { freq: 523.25, start: 0, duration: 0.13, gain: 0.08, type: "triangle" }, // C5
    { freq: 659.25, start: 0.075, duration: 0.13, gain: 0.085, type: "triangle" }, // E5
    { freq: 783.99, start: 0.15, duration: 0.15, gain: 0.09, type: "triangle" }, // G5
    { freq: 1046.5, start: 0.23, duration: 0.34, gain: 0.095, type: "sine" }, // C6
    { freq: 1318.5, start: 0.25, duration: 0.32, gain: 0.04, type: "sine" }, // E6 shimmer
  ]);
}

/** Playful friendly two-note chirp when tapping Kinder or a scholar companion. */
export function playCompanionChirp(): void {
  scheduleNotes([
    { freq: 698.46, slideTo: 783.99, start: 0, duration: 0.07, gain: 0.06, type: "sine" },
    { freq: 880, slideTo: 1046.5, start: 0.07, duration: 0.11, gain: 0.065, type: "sine" },
  ]);
}
