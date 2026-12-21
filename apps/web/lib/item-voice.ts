import { asksForQuestion, type KcItemsPayload } from "./kc-items.ts";

/** Goals-lesson speech is per child and per turn. Never use the shared static cache. */
export const ITEM_VOICE_CACHE_SCOPE = "ephemeral_turn" as const;

export const SURENESS_CHOICES = [
  { id: "guessing", label: "Guessing" },
  { id: "pretty_sure", label: "Pretty sure" },
  { id: "certain", label: "Certain" },
] as const;

export const SURENESS_SPEECH = "How sure are you? Guessing, pretty sure, or certain.";

const SPOKEN_NUMBERS = ["One", "Two", "Three", "Four"] as const;

export function replyButtonLabel(button: { intent: string; label: string }): string {
  if (!asksForQuestion(button)) return button.label;
  const folded = button.label.trim().toLocaleLowerCase().replace(/[.!?…]+$/g, "");
  if (folded === "i'm curious" || folded === "im curious" || folded === "curious") return button.label;
  return "I have a question";
}

export function numberedChoiceSpeech(labels: string[]): string {
  return labels
    .map((label, index) => `${SPOKEN_NUMBERS[index] ?? String(index + 1)}, ${label}`)
    .join(". ");
}

export function replyButtonsSpeech(buttons: KcItemsPayload["buttons"]): string {
  const labels = buttons.map((button) => replyButtonLabel(button)).filter((label) => label.trim());
  if (!labels.length) return "";
  return `You can say: ${numberedChoiceSpeech(labels)}.`;
}

export function quickCheckSpeech(question: string, options: string[]): string {
  const stem = question.trim();
  const choices = numberedChoiceSpeech(options.filter((option) => option.trim()));
  if (!stem) return choices;
  if (!choices) return stem;
  return `${stem} ${choices}.`;
}

export function handsFreeLessonSpeech(input: {
  reply: string;
  buttons?: KcItemsPayload["buttons"];
  openCheck?: { question: string; options: string[] } | null;
}): string {
  const parts = [input.reply.trim()];
  if (input.openCheck) {
    parts.push(quickCheckSpeech(input.openCheck.question, input.openCheck.options));
  } else if (input.buttons?.length) {
    parts.push(replyButtonsSpeech(input.buttons));
  }
  return parts.filter(Boolean).join(" ");
}
