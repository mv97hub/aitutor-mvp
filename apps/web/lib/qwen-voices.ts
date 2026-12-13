import { createHash } from "node:crypto";

export const QWEN_TTS_PRIMARY_MODEL = "qwen/qwen-audio-3.1-tts-next";
export const QWEN_TTS_FALLBACK_MODEL = "qwen/qwen-audio-3.1-tts-flash";
export const QWEN_ASR_MODEL = "qwen/qwen-audio-3.1-asr-flash";
export const MAX_TTS_INPUT_CHARS = 1600;

export type VoicePresetId =
  | "gentle_guide"
  | "warm_coach"
  | "calm_mentor"
  | "storyteller"
  | "curious_explorer";

export type VoicePresetSpec = {
  id: VoicePresetId;
  label: string;
  seed: number;
  stylePrompt: string;
  flashVoice: string;
};

export const QWEN_VOICE_PRESETS: Record<VoicePresetId, VoicePresetSpec> = {
  gentle_guide: {
    id: "gentle_guide",
    label: "Gentle Guide",
    seed: 4101,
    stylePrompt:
      "Warm, calm, reassuring human tutor voice; unhurried cadence, gentle encouraging inflection, zero sharp emphasis or theatrical urgency, clear articulation for a young learner.",
    flashVoice: "Emily_v3.1",
  },
  warm_coach: {
    id: "warm_coach",
    label: "Warm Coach",
    seed: 4102,
    stylePrompt:
      "Friendly, upbeat human learning coach; clear natural conversational warmth, steady supportive energy, crisp consonants, encouraging without sounding childish.",
    flashVoice: "Eric_v3.1",
  },
  calm_mentor: {
    id: "calm_mentor",
    label: "Calm Mentor",
    seed: 4103,
    stylePrompt:
      "Thoughtful, composed academic mentor; clear measured pacing, warm intellectual curiosity, natural pauses at clause boundaries.",
    flashVoice: "Luna_v3.1",
  },
  storyteller: {
    id: "storyteller",
    label: "Storyteller",
    seed: 4104,
    stylePrompt:
      "Expressive, engaging audiobook narrator for young readers; vivid warmth, clear sentence rhythm, natural wonder on questions without exaggerated cartoon voices.",
    flashVoice: "Ava_v3.1",
  },
  curious_explorer: {
    id: "curious_explorer",
    label: "Curious Explorer",
    seed: 4105,
    stylePrompt:
      "Bright, curious science and field-guide companion; observant friendly tone, crisp diction on technical terms, inviting and collaborative.",
    flashVoice: "Luca_v3.1",
  },
};

export function resolvePresetSpec(raw?: string | null): VoicePresetSpec {
  const key = String(raw || "").trim().toLowerCase() as VoicePresetId;
  return QWEN_VOICE_PRESETS[key] ?? QWEN_VOICE_PRESETS.warm_coach;
}

export function clampSpeechSpeed(raw?: number | string | null): number {
  const num = typeof raw === "number" ? raw : Number(raw);
  if (!Number.isFinite(num)) return 1.0;
  const clamped = Math.min(1.25, Math.max(0.75, num));
  return Math.round(clamped * 100) / 100;
}

export function formatSpeedKey(speed: number): string {
  return clampSpeechSpeed(speed).toFixed(2);
}

const COMMON_FRACTIONS: Record<string, string> = {
  "1/2": "one half",
  "1/3": "one third",
  "2/3": "two thirds",
  "1/4": "one fourth",
  "3/4": "three fourths",
  "1/5": "one fifth",
  "2/5": "two fifths",
  "3/5": "three fifths",
  "4/5": "four fifths",
  "1/8": "one eighth",
  "3/8": "three eighths",
  "5/8": "five eighths",
  "7/8": "seven eighths",
};

/** Clean Markdown, code fences, and common math symbols into natural spoken text. */
export function sanitizeTextForSpeech(raw: string): string {
  let text = String(raw || "");

  // Replace multi-line fenced code blocks with a brief spoken cue
  text = text.replace(/```[\s\S]*?```/g, (block) => {
    const lines = block.replace(/^```[^\n]*\n?|```$/g, "").trim().split("\n");
    if (lines.length > 2) return " (see the code example on screen) ";
    return ` ${lines.join(" ")} `;
  });

  // Strip Markdown links [label](url) -> label
  text = text.replace(/\[([^\]]+)\]\([^)]+\)/g, "$1");
  // Strip heading markers, blockquotes, list bullets
  text = text.replace(/^\s{0,3}(?:#{1,6}\s+|>\s+|[-*+]\s+)/gm, "");
  // Strip inline code, bold, italic, strikethrough wrappers
  text = text.replace(/`([^`]+)`/g, "$1");
  text = text.replace(/\*\*([^*]+)\*\*/g, "$1");
  text = text.replace(/__([^_]+)__/g, "$1");
  text = text.replace(/\*([^*]+)\*/g, "$1");
  text = text.replace(/~~([^~]+)~~/g, "$1");

  // Natural math & arrow phrasing
  text = text.replace(/\s*(?:->|→|=>|⇒)\s*/g, " leads to ");
  text = text.replace(/\s*(?:>=|≥)\s*/g, " greater than or equal to ");
  text = text.replace(/\s*(?:<=|≤)\s*/g, " less than or equal to ");
  text = text.replace(/\s*(?:!=|≠)\s*/g, " not equal to ");
  text = text.replace(/\b(\d+\/\d+)\b/g, (match) => COMMON_FRACTIONS[match] ?? match);

  // Normalize whitespace and cap length on a sentence/word boundary
  text = text.replace(/\s+/g, " ").trim();
  if (text.length > MAX_TTS_INPUT_CHARS) {
    const slice = text.slice(0, MAX_TTS_INPUT_CHARS);
    const lastStop = Math.max(slice.lastIndexOf(". "), slice.lastIndexOf("? "), slice.lastIndexOf("! "));
    text = (lastStop > 200 ? slice.slice(0, lastStop + 1) : slice.replace(/\s+\S*$/, "")).trim();
  }
  return text;
}

export function buildTtsNextInput(preset: VoicePresetSpec, cleanText: string): string {
  return `[Speaker style: ${preset.stylePrompt}]\n\n${cleanText}`;
}

export function ttsCacheKey(model: string, presetId: string, speed: number, normalizedText: string): string {
  const payload = `v1|${model}|${presetId}|${formatSpeedKey(speed)}|${normalizedText}`;
  return createHash("sha256").update(payload, "utf8").digest("hex");
}

export function estimateSpeechTokens(text: string): { inputTokens: number; outputTokens: number } {
  const words = text.trim() ? text.trim().split(/\s+/).length : 0;
  const inputTokens = Math.max(1, Math.round(words * 1.4));
  // ~5.4 audio tokens per spoken word on Qwen Audio 3.1 TTS
  const outputTokens = Math.max(1, Math.round(words * 5.4));
  return { inputTokens, outputTokens };
}
