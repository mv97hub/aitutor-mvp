/** Levers on the child chat. A value is stored only when it differs from the saved setting. */

export type ChildKey = "response_length" | "challenge_appetite" | "explanation_style" | "communication_tone";
export type OverKey = "scaffolding_escalation" | "stay_on_course" | "encouragement_style";

export type Overlay = {
  child?: Partial<Record<ChildKey, string>>;
  overarching?: Partial<Record<OverKey, string>>;
  blocks?: Record<string, Record<string, string | number>>;
};

export type TutorConfigSlice = {
  overarching?: Record<string, string | number | boolean | null | undefined>;
  blocks?: Record<string, Record<string, string | number | boolean | null | undefined>>;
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

const OVER_KEYS: OverKey[] = ["scaffolding_escalation", "stay_on_course", "encouragement_style"];

const DEPTH_BLOCKS = new Set(["topic_goal", "explanation", "case_study"]);

const RETRY_FIELD: Record<string, { field: string; min: number; max: number }> = {
  topic_goal: { field: "max_retries_before_reveal", min: 1, max: 5 },
  case_study: { field: "max_retries_before_reveal", min: 1, max: 5 },
  socratic: { field: "max_retries_before_reveal", min: 1, max: 5 },
  worked_example: { field: "max_retries_before_reveal", min: 1, max: 4 },
  spot_the_flaw: { field: "max_retries_before_reveal", min: 1, max: 4 },
  teach_back: { field: "max_retries_before_reveal", min: 1, max: 4 },
  retrieval_check: { field: "max_retries_before_reveal", min: 1, max: 4 },
  mcq: { field: "max_retry_attempts", min: 1, max: 4 },
  passage_ela: { field: "passage_ela_max_attempts_per_step", min: 1, max: 4 },
};

const BLOCK_DEFAULTS: Record<string, Record<string, string | number | boolean>> = {
  topic_goal: { explanation_depth: 3, max_retries_before_reveal: 3 },
  mcq: { max_retry_attempts: 2 },
  case_study: { explanation_depth: 3, max_retries_before_reveal: 3 },
  socratic: { max_retries_before_reveal: 3 },
  worked_example: { max_retries_before_reveal: 2 },
  spot_the_flaw: { max_retries_before_reveal: 2 },
  teach_back: { max_retries_before_reveal: 2 },
  retrieval_check: { max_retries_before_reveal: 2 },
  explanation: {
    explanation_depth: 4,
    check_in_prompt_style: "questions_or_elaborate",
    allow_depth_override_student_length: true,
  },
  passage_ela: { passage_ela_max_attempts_per_step: 2 },
};

const OVER_DEFAULTS: Record<OverKey, string> = {
  scaffolding_escalation: "progressive_nudge_then_scaffold",
  stay_on_course: "brief_answer_then_return",
  encouragement_style: "process_praise",
};

export type RetryControl = { field: string; min: number; max: number; locked: boolean };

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
  if (source.blocks && typeof source.blocks === "object") {
    const blocks: NonNullable<Overlay["blocks"]> = {};
    for (const [blockType, fields] of Object.entries(source.blocks)) {
      if (!fields || typeof fields !== "object") continue;
      const cleaned: Record<string, string | number> = {};
      for (const [key, value] of Object.entries(fields)) {
        if (typeof value === "string" && value) cleaned[key] = value;
        else if (typeof value === "number" && Number.isFinite(value)) cleaned[key] = value;
      }
      if (Object.keys(cleaned).length) blocks[blockType] = cleaned;
    }
    if (Object.keys(blocks).length) next.blocks = blocks;
  }
  return next;
}

export function showDepth(blockType: string): boolean {
  return DEPTH_BLOCKS.has(blockType);
}

export function showMiss(blockType: string): boolean {
  return blockType !== "explanation" && blockType !== "curiosity";
}

export function showCheckIn(blockType: string): boolean {
  return blockType === "explanation";
}

export function retryControl(blockType: string, timed: boolean): RetryControl | null {
  const spec = RETRY_FIELD[blockType];
  if (!spec) return null;
  if (timed) return { field: spec.field, min: 1, max: 1, locked: true };
  return { ...spec, locked: false };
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

export function readBlock(
  overlay: Overlay,
  config: TutorConfigSlice | null | undefined,
  blockType: string,
  field: string,
): string | number {
  const over = overlay.blocks?.[blockType]?.[field];
  if (typeof over === "number" || (typeof over === "string" && over)) return over;
  const stored = config?.blocks?.[blockType]?.[field];
  if (typeof stored === "number" || (typeof stored === "string" && stored)) return stored;
  const fallback = BLOCK_DEFAULTS[blockType]?.[field];
  if (typeof fallback === "number" || typeof fallback === "string") return fallback;
  return "";
}

export function blockChanged(
  overlay: Overlay,
  config: TutorConfigSlice | null | undefined,
  blockType: string,
  field: string,
): boolean {
  const over = overlay.blocks?.[blockType]?.[field];
  if (over === undefined || over === "") return false;
  const baseline = readBlock({ ...overlay, blocks: omitBlockField(overlay.blocks, blockType, field) }, config, blockType, field);
  return String(over) !== String(baseline);
}

export function writeBlock(
  overlay: Overlay,
  config: TutorConfigSlice | null | undefined,
  blockType: string,
  field: string,
  value: string | number,
): Overlay {
  const baseline = readBlock(
    { ...overlay, blocks: omitBlockField(overlay.blocks, blockType, field) },
    config,
    blockType,
    field,
  );
  const blocks = { ...(overlay.blocks ?? {}) };
  const slot = { ...(blocks[blockType] ?? {}) };
  if (value === "" || String(value) === String(baseline)) delete slot[field];
  else slot[field] = value;
  if (Object.keys(slot).length) blocks[blockType] = slot;
  else delete blocks[blockType];
  const next: Overlay = { ...overlay };
  if (Object.keys(blocks).length) next.blocks = blocks;
  else delete next.blocks;
  return next;
}

export function depthOverrideOn(config: TutorConfigSlice | null | undefined): boolean {
  const stored = config?.blocks?.explanation?.allow_depth_override_student_length;
  if (typeof stored === "boolean") return stored;
  return true;
}

export function nextReplyLine(blockType: string): string {
  if (blockType === "explanation") return "Next reply uses this. This chat stays on this explanation.";
  return "Next reply uses this. This chat stays on this step.";
}

export function lengthNote(blockType: string, overrideOn: boolean): string {
  if (blockType === "explanation" && overrideOn) {
    return "Balanced and Shorter still cap this explanation. Longer can run past that when depth is 3 or more.";
  }
  if (blockType === "explanation") {
    return "Shorter, Balanced, and Longer stay inside the saved length on this explanation.";
  }
  return "Response length. Longer is a fuller reply. Shorter is one or two sentences.";
}

export function depthNote(blockType: string, depth: number): string {
  const shown = Math.min(5, Math.max(1, depth || 1));
  if (blockType === "explanation") {
    return `Explanation depth, ${shown} of 5, on this explanatory walkthrough.`;
  }
  if (blockType === "case_study") {
    return `Explanation depth, ${shown} of 5, for this case. The next explanation goes further.`;
  }
  return `Explanation depth, ${shown} of 5, for this topic-and-goal step. The next explanation goes further.`;
}

export function tryNote(min: number, max: number, locked: boolean): string {
  if (locked) return "A timed course keeps this at 1.";
  return `Misses on this step before the tutor states the answer. This step allows ${min} to ${max}.`;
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

function omitBlockField(
  blocks: Overlay["blocks"],
  blockType: string,
  field: string,
): Overlay["blocks"] {
  if (!blocks) return {};
  const next = { ...blocks };
  const slot = { ...(next[blockType] ?? {}) };
  delete slot[field];
  if (Object.keys(slot).length) next[blockType] = slot;
  else delete next[blockType];
  return next;
}
