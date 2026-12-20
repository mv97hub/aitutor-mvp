/**
 * The parent course builder shell. These helpers decide what the page shows.
 * They do not call a model.
 */

import { CURRICULA } from "./kc-standards.ts";
import {
  DEFAULT_KC_MODEL,
  KC_MODELS,
  explicitKcModel,
  kcModelLabel,
  usesOpenRouter,
  type KcModel,
} from "./kc-models.ts";

export const PASTE_CHAR_LIMIT = 100_000;
export const PASTE_TOPIC_LIMIT = 120;

export const BUILDER_STEPS = [
  { id: "describe", label: "Describe" },
  { id: "shape", label: "Shape" },
  { id: "outline", label: "Outline" },
  { id: "build", label: "Build" },
  { id: "review", label: "Review and publish" },
] as const;

export type BuilderStep = (typeof BUILDER_STEPS)[number]["id"];

export const BUILDER_DEPTHS = [
  { id: "intro", label: "Quick intro", range: "4 to 6 lessons", detail: "A first look. Good for a weekend." },
  { id: "standard", label: "Standard", range: "8 to 12 lessons", detail: "Builds the skill step by step and ends with a capstone." },
  { id: "deep", label: "Deep dive", range: "15 to 25 lessons", detail: "Slower steps, more practice, and review of earlier ideas." },
] as const;

export const SYLLABUS_DEPTH = {
  id: "curriculum",
  label: "Match my syllabus",
  range: "One lesson per topic",
  detail: "Uses your paste, in your order.",
} as const;

export const READING_LEVELS = [
  { id: "easier", label: "Easier" },
  { id: "age", label: "Matches the age" },
  { id: "stronger", label: "Stronger reader" },
] as const;

export const COURSE_STYLES = [
  { id: "mastery", label: "Mastery" },
  { id: "time_boxed", label: "Fit a time limit" },
  { id: "curiosity", label: "Curiosity path" },
] as const;

/** The ten types a parent can switch. topic_goal stays on and is not shown. */
export const ACTIVITY_CHOICES = [
  { id: "explanation", label: "Explanation" },
  { id: "worked_example", label: "Worked example" },
  { id: "mcq", label: "Multiple choice" },
  { id: "spot_the_flaw", label: "Spot the flaw" },
  { id: "teach_back", label: "Teach-back" },
  { id: "retrieval_check", label: "Retrieval check" },
  { id: "socratic", label: "Socratic discussion" },
  { id: "case_study", label: "Case study" },
  { id: "curiosity", label: "Curiosity hook" },
  { id: "passage_ela", label: "Reading passage" },
] as const;

export const HIDDEN_ACTIVITY = "topic_goal";

/** The five lesson recipes. Order matches apps/api/app/block_catalog.py. */
export const LESSON_RECIPES = [
  { label: "How-to skill", types: ["curiosity", "explanation", "worked_example", "spot_the_flaw", "mcq"] },
  { label: "How something works", types: ["curiosity", "explanation", "case_study", "spot_the_flaw", "teach_back"] },
  { label: "Reading a text", types: ["curiosity", "passage_ela", "case_study", "socratic", "teach_back"] },
  { label: "Facts and words", types: ["curiosity", "explanation", "mcq", "retrieval_check"] },
  { label: "Weighing ideas", types: ["case_study", "socratic", "teach_back"] },
] as const;

const UNIT_HEADER =
  /^(?:(?:unit|chapter|module|week|part|section|topic|lesson)\s+\d+\b(?:\s*[:–—-]\s*(.+)|\s*\.\s+(?!\d)(.+)|\s+(?!\d)(.+))|#+\s*(.+))$/i;
const BULLET = /^(?:[-*•–—·∙●○◦▪▸►‣⁃]|\d+[.)])\s+/;

export type BuilderKeys = { openai: boolean; openrouter: boolean };

export type SyllabusCount = {
  units: number;
  topics: number;
  characters: number;
  overTopics: boolean;
  overCharacters: boolean;
};

export function builderKeysFromEnv(env: { OPENAI_API_KEY?: string; OPENROUTER_API_KEY?: string }): BuilderKeys {
  return {
    openai: Boolean(env.OPENAI_API_KEY?.trim()),
    openrouter: Boolean(env.OPENROUTER_API_KEY?.trim()),
  };
}

export function modelIsSetUp(model: string, keys: BuilderKeys): boolean {
  return usesOpenRouter(model) ? keys.openrouter : keys.openai;
}

export type ModelChoice = { model: KcModel | null; note: string };

/**
 * The model the menu should show.
 * A saved choice stays when its key is present.
 * gpt-6-luna is the default. When its key is missing and another model is set up, that model is picked.
 */
export function builderModelChoice(preferred: string | null | undefined, keys: BuilderKeys): ModelChoice {
  const available = KC_MODELS.filter((id) => modelIsSetUp(id, keys));
  if (available.length === 0) return { model: null, note: "" };
  const wanted = explicitKcModel(preferred);
  if (wanted && available.includes(wanted)) return { model: wanted, note: "" };
  if (available.includes(DEFAULT_KC_MODEL)) {
    if (wanted && wanted !== DEFAULT_KC_MODEL) {
      return {
        model: DEFAULT_KC_MODEL,
        note: `${kcModelLabel(wanted)} is not set up, so this course uses ${kcModelLabel(DEFAULT_KC_MODEL)}.`,
      };
    }
    return { model: DEFAULT_KC_MODEL, note: "" };
  }
  const picked = available[0];
  const because = wanted && wanted !== picked ? kcModelLabel(wanted) : kcModelLabel(DEFAULT_KC_MODEL);
  return { model: picked, note: `${because} is not set up, so this course uses ${kcModelLabel(picked)}.` };
}

/**
 * The sentence under the menu.
 * Picking a fallback keeps the explanation until the parent chooses that model themselves.
 */
export function modelMenuNote(saved: string | null | undefined, shown: string, keys: BuilderKeys): string {
  const resolved = builderModelChoice(saved, keys);
  const choice = builderModelChoice(shown, keys);
  if (choice.model && choice.model === resolved.model && saved !== resolved.model) return resolved.note;
  return choice.note;
}

export function openingStep(step: string | null | undefined): BuilderStep {
  const match = BUILDER_STEPS.find((item) => item.id === step);
  return match ? match.id : "describe";
}

export function stepIndex(step: BuilderStep): number {
  return BUILDER_STEPS.findIndex((item) => item.id === step) + 1;
}

/** Units and topic lines in a paste. Counted in the browser. No model call. */
export function syllabusCount(text: string): SyllabusCount {
  let units = 0;
  let topics = 0;
  for (const raw of String(text || "").split(/\r?\n/)) {
    const line = raw.trim();
    if (!line) continue;
    if (UNIT_HEADER.test(line)) {
      units += 1;
      continue;
    }
    if (!line.replace(BULLET, "").trim()) continue;
    topics += 1;
  }
  const characters = String(text || "").length;
  return {
    units,
    topics,
    characters,
    overTopics: topics > PASTE_TOPIC_LIMIT,
    overCharacters: characters > PASTE_CHAR_LIMIT,
  };
}

export function syllabusHasShape(count: SyllabusCount): boolean {
  return count.topics >= 2 || (count.units > 0 && count.topics > 0);
}

export function syllabusCountLabel(count: SyllabusCount): string {
  if (count.units === 0 && count.topics === 0) return "No topics yet.";
  const parts: string[] = [];
  if (count.units > 0) parts.push(count.units === 1 ? "1 unit" : `${count.units} units`);
  if (count.topics > 0) parts.push(count.topics === 1 ? "1 topic" : `${count.topics} topics`);
  let line = parts.join(" · ");
  if (count.overTopics) line += `. A course can use ${PASTE_TOPIC_LIMIT} topics.`;
  if (count.overCharacters) {
    line += ` The paste stops at ${PASTE_CHAR_LIMIT.toLocaleString("en-US")} characters.`;
  }
  return line;
}

/** Lesson types whose recipe would keep exactly one activity, or none. */
export function thinLessonWarnings(allowed: readonly string[]): string[] {
  const on = new Set(allowed);
  const warnings: string[] = [];
  for (const recipe of LESSON_RECIPES) {
    const kept = recipe.types.filter((type) => on.has(type)).length;
    if (kept === 1) warnings.push(`A ${recipe.label.toLowerCase()} lesson would have only one activity.`);
    if (kept === 0) warnings.push(`A ${recipe.label.toLowerCase()} lesson would have none of its usual activities.`);
  }
  return warnings;
}

export function depthLabel(depth: string): string {
  if (depth === SYLLABUS_DEPTH.id) return SYLLABUS_DEPTH.label;
  return BUILDER_DEPTHS.find((item) => item.id === depth)?.label ?? "Standard";
}

export function styleLabel(kind: string): string {
  return COURSE_STYLES.find((item) => item.id === kind)?.label ?? "Mastery";
}

export function standardLabel(id: string): string {
  return CURRICULA.find((item) => item.id === id)?.label ?? "None";
}

export const NO_KEY_BANNER = "The course builder is not switched on yet. Please tell the person who runs this site.";

export type DescribeCard = {
  title: string;
  goal: string;
  audience: string;
  interests: string;
};

export type SimilarCourse = { id: string; title: string };

export type ParentBuilderCourse = {
  id: string;
  title: string;
  description: string;
  audience: string;
  kind: string;
  minutes: number | null;
  allowed_block_types: string[];
  intake: Record<string, unknown>;
  step: string;
  model: string;
  status: "draft" | "published";
  published_at: string | null;
  lesson_count: number;
  updated_at: string;
  editable: boolean;
  brief: string;
  questions: string[];
  answers: { question: string; answer: string }[];
  standards: { code: string; text: string }[];
  standards_source: string;
  pipeline_stage: string;
  describe_message: string;
  describe_understood: boolean;
  describe_phase: string;
  describe_error: string;
  describe_card: DescribeCard;
  similar: SimilarCourse[];
  show_maker: boolean;
  maker_name: string;
  publish_gaps: string[];
  lesson_format?: "blocks" | "items";
  lessons?: { id: string; title: string; learning_spec?: Record<string, unknown> }[];
};
