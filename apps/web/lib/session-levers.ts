/** Levers on the child chat. A value is stored only when it differs from the saved setting. */

export type ChildKey = "response_length" | "challenge_appetite" | "explanation_style" | "communication_tone";
export type OverKey = "scaffolding_escalation" | "stay_on_course" | "encouragement_style" | "check_in_prompt_style";

export type Overlay = {
  child?: Partial<Record<ChildKey, string>>;
  overarching?: Partial<Record<OverKey, string>> & { explanation_depth?: number };
};

export type TutorConfigSlice = {
  overarching?: Record<string, string | number | boolean | null | undefined>;
};

export const LENGTHS = [
  ["bite_sized", "Shorter"],
  ["balanced", "Balanced"],
  ["detailed", "Longer"],
] as const;

export const CHALLENGES = [
  ["needs_reassurance", "Gentle"],
  ["steady", "Steady"],
  ["loves_a_challenge", "A stretch"],
] as const;

export const EXPLAINS = [
  ["concrete_examples", "Examples"],
  ["step_by_step", "Steps"],
  ["visual_spatial", "Pictures"],
  ["story_and_analogy", "A story"],
  ["pattern_and_rule", "The rule"],
] as const;

export const TONES = [
  ["calm_and_gentle", "Calm"],
  ["warm_and_encouraging", "Warm"],
  ["playful_and_curious", "Playful"],
  ["direct_and_matter_of_fact", "Direct"],
] as const;

export const MISSES = [
  ["socratic_probing", "Ask more"],
  ["progressive_nudge_then_scaffold", "Nudge, then help"],
  ["worked_example_on_first_miss", "A similar step"],
] as const;

export const SIDES = [
  ["strict", "Stick to this"],
  ["brief_answer_then_return", "Answer, then back"],
  ["exploratory", "Go with it"],
] as const;

export const PRAISE = [
  ["process_praise", "Name the move"],
  ["matter_of_fact_confirm", "Just confirm"],
  ["minimal", "Stay quiet"],
] as const;

export const CHECKINS = [
  ["questions_or_elaborate", "Any questions?"],
  ["curiosity_invitation", "What do you wonder?"],
  ["brief_ready_check", "Ready to go on?"],
] as const;

const CHILD_KEYS: ChildKey[] = [
  "response_length",
  "challenge_appetite",
  "explanation_style",
  "communication_tone",
];

const OVER_KEYS: OverKey[] = ["scaffolding_escalation", "stay_on_course", "encouragement_style", "check_in_prompt_style"];

const OVER_DEFAULTS: Record<OverKey, string> = {
  scaffolding_escalation: "progressive_nudge_then_scaffold",
  stay_on_course: "brief_answer_then_return",
  encouragement_style: "process_praise",
  check_in_prompt_style: "questions_or_elaborate",
};

export function asOverlay(raw: unknown): Overlay {
  if (!raw || typeof raw !== "object") return {};
  const source = raw as Overlay;
  const next: Overlay = {};
  if (source.child && typeof source.child === "object") {
    const child: Partial<Record<ChildKey, string>> = {};
    for (const key of CHILD_KEYS) {
      const value = source.child[key];
      if (typeof value === "string" && value) child[key] = value;
    }
    if (Object.keys(child).length) next.child = child;
  }
  if (source.overarching && typeof source.overarching === "object") {
    const overarching: Partial<Record<OverKey, string>> = {};
    for (const key of OVER_KEYS) {
      const value = source.overarching[key];
      if (typeof value === "string" && value) overarching[key] = value;
    }
    if (Object.keys(overarching).length) next.overarching = overarching;
  }
  const depth = source.overarching && typeof source.overarching === "object"
    ? (source.overarching as { explanation_depth?: unknown }).explanation_depth
    : undefined;
  if (typeof depth === "number" && Number.isInteger(depth) && depth >= 1 && depth <= 5) {
    next.overarching = { ...(next.overarching ?? {}), explanation_depth: depth };
  }
  return next;
}

export function showDepth(_blockType?: string): boolean {
  return true;
}

export function showMiss(_blockType?: string): boolean {
  return true;
}

export function showCheckIn(_blockType?: string): boolean {
  return true;
}

export function readChild(overlay: Overlay, baseline: string, key: ChildKey): string {
  const value = overlay.child?.[key];
  return typeof value === "string" && value ? value : baseline;
}

export function childChanged(overlay: Overlay, baseline: string, key: ChildKey): boolean {
  const value = overlay.child?.[key];
  return typeof value === "string" && value !== "" && value !== baseline;
}

export function writeChild(overlay: Overlay, baseline: string, key: ChildKey, value: string): Overlay {
  const child = { ...(overlay.child ?? {}) };
  if (!value || value === baseline) delete child[key];
  else child[key] = value;
  const next: Overlay = { ...overlay };
  if (Object.keys(child).length) next.child = child;
  else delete next.child;
  return next;
}

export function withoutChild(overlay: Overlay): Overlay {
  const next: Overlay = { ...overlay };
  delete next.child;
  return next;
}

export function readOver(overlay: Overlay, config: TutorConfigSlice | null | undefined, key: OverKey): string {
  const value = overlay.overarching?.[key];
  if (typeof value === "string" && value) return value;
  const stored = config?.overarching?.[key];
  if (typeof stored === "string" && stored) return stored;
  return OVER_DEFAULTS[key];
}

export function overChanged(overlay: Overlay, config: TutorConfigSlice | null | undefined, key: OverKey): boolean {
  const value = overlay.overarching?.[key];
  if (typeof value !== "string" || !value) return false;
  return value !== readOver({ ...overlay, overarching: {} }, config, key);
}

export function writeOver(overlay: Overlay, config: TutorConfigSlice | null | undefined, key: OverKey, value: string): Overlay {
  const baseline = readOver({ ...overlay, overarching: omitKey(overlay.overarching, key) }, config, key);
  const overarching = { ...(overlay.overarching ?? {}) };
  if (!value || value === baseline) delete overarching[key];
  else overarching[key] = value;
  const next: Overlay = { ...overlay };
  if (Object.keys(overarching).length) next.overarching = overarching;
  else delete next.overarching;
  return next;
}

export function readDepth(overlay: Overlay, config: TutorConfigSlice | null | undefined): number {
  const over = overlay.overarching?.explanation_depth;
  if (typeof over === "number" && over >= 1 && over <= 5) return over;
  const stored = config?.overarching?.explanation_depth;
  if (typeof stored === "number" && stored >= 1 && stored <= 5) return stored;
  return 4;
}

export function depthChanged(overlay: Overlay, config: TutorConfigSlice | null | undefined): boolean {
  const over = overlay.overarching?.explanation_depth;
  if (typeof over !== "number") return false;
  return over !== readDepth({ ...overlay, overarching: { ...(overlay.overarching ?? {}), explanation_depth: undefined } }, config);
}

export function writeDepth(overlay: Overlay, config: TutorConfigSlice | null | undefined, value: number): Overlay {
  const baseline = readDepth({ ...overlay, overarching: { ...(overlay.overarching ?? {}), explanation_depth: undefined } }, config);
  const overarching = { ...(overlay.overarching ?? {}) };
  if (value === baseline) delete overarching.explanation_depth;
  else overarching.explanation_depth = value;
  const next: Overlay = { ...overlay };
  if (Object.keys(overarching).length) next.overarching = overarching;
  else delete next.overarching;
  return next;
}

export function depthOverrideOn(_config?: TutorConfigSlice | null): boolean {
  return true;
}

export function nextReplyLine(_blockType?: string): string {
  return "Next reply uses this. This chat stays on this lesson.";
}

export function lengthNote(_blockType?: string, _overrideOn?: boolean): string {
  return "Response length. Longer is a fuller reply. Shorter is one or two sentences.";
}

export function depthNote(_blockType: string, depth: number): string {
  const shown = Math.min(5, Math.max(1, depth || 1));
  return `Explanation depth, ${shown} of 5, on this lesson.`;
}

export function childSettings(overlay: Overlay, baseline: Record<ChildKey, string>) {
  return {
    response_length: readChild(overlay, baseline.response_length, "response_length"),
    challenge_appetite: readChild(overlay, baseline.challenge_appetite, "challenge_appetite"),
    explanation_style: readChild(overlay, baseline.explanation_style, "explanation_style"),
    communication_tone: readChild(overlay, baseline.communication_tone, "communication_tone"),
  };
}

export function settingsBody(values: ReturnType<typeof childSettings>) {
  return {
    response_length: values.response_length,
    challenge_appetite: values.challenge_appetite,
    explanation_style: values.explanation_style,
    modality: values.explanation_style,
    communication_tone: values.communication_tone,
    child_profile: {
      response_length: values.response_length,
      challenge_appetite: values.challenge_appetite,
      explanation_style: values.explanation_style,
      communication_tone: values.communication_tone,
    },
  };
}

function omitKey<T extends string>(source: Partial<Record<T, string>> | undefined, key: T): Partial<Record<T, string>> {
  const next: Partial<Record<T, string>> = { ...(source ?? {}) };
  delete next[key];
  return next;
}

