import type { KcPipeline, KcPipelineStage } from "./kc.ts";
import { UNREADABLE_OBJECT_REPLY } from "./kc-stage-schema.ts";

/** One lesson's activities. The creator call stops at this many output tokens. */
export const LESSON_TOKEN_LIMIT = 8000;

/** Output ceiling for one stage call. A unit is a handful of descriptions, the blueprint is the largest plan. */
export const STAGE_TOKEN_LIMITS: Record<KcPipelineStage, number> = {
  brief: 3000,
  blueprint: 16000,
  unit: 10000,
  review: 16000,
};

/** A reply that fails a check is tried once more. A busy provider gets more tries, after a wait. */
export const STAGE_ATTEMPTS = 2;

/** Waits before the second and third try when the provider is busy or the connection dropped. */
export const BUSY_RETRY_WAITS_MS = [2_000, 4_000] as const;

export type ProviderErrorKind = "reply" | "busy" | "key";

const KEY_ERROR =
  /api[_ ]key|incorrect api key|invalid api key|missing api key|openai_api_key|openrouter_api_key|\.env|invalid_api_key|unauthorized|authentication/i;
const BUSY_ERROR =
  /rate limit|too many requests|\b429\b|overloaded|timeout|timed out|econnreset|econnrefused|socket hang up|fetch failed|network error|\b503\b|\b502\b|\b504\b|unavailable|connection (?:reset|dropped|closed)/i;

export function providerErrorText(error: unknown): string {
  if (error instanceof Error && error.message) return error.message;
  return typeof error === "string" ? error : "";
}

/** Sort a provider failure. A bad reply is checked again. A busy provider waits. A bad key stops. */
export function providerErrorKind(error: unknown): ProviderErrorKind {
  const text = providerErrorText(error);
  if (KEY_ERROR.test(text)) return "key";
  if (BUSY_ERROR.test(text)) return "busy";
  return "reply";
}

/**
 * Milliseconds to wait before another try, or null when this failure stops.
 * `attempt` is how many tries have already failed, starting at 0.
 */
export function providerRetryWait(kind: ProviderErrorKind, attempt: number, replyAttempts = STAGE_ATTEMPTS): number | null {
  if (kind === "key") return null;
  if (kind === "reply") return attempt + 1 < replyAttempts ? 0 : null;
  if (attempt < 0 || attempt >= BUSY_RETRY_WAITS_MS.length) return null;
  return BUSY_RETRY_WAITS_MS[attempt];
}

/** The sentence a parent sees. Developer text about env files is never included. */
export function parentModelFailure(kind: ProviderErrorKind, error: unknown): string {
  if (kind === "key") return "This model could not be used. Please tell the person who runs this site.";
  if (kind === "busy") return "The model is busy right now. You can fill in the form, or try again in a moment.";
  const text = providerErrorText(error).replace(/\s+/g, " ").trim();
  if (/no object generated|could not parse the response/i.test(text)) return UNREADABLE_OBJECT_REPLY;
  if (!text || text.length > 180 || /\.env|openai_api_key|openrouter_api_key/i.test(text)) {
    return "That reply could not be used. You can fill in the form instead.";
  }
  return text.endsWith(".") ? text : `${text}.`;
}

function defaultWait(ms: number): Promise<void> {
  if (ms <= 0) return Promise.resolve();
  return new Promise((resolve) => setTimeout(resolve, ms));
}

export type StageCall = {
  label?: string;
  system_prompt: string;
  user_prompt: string;
  schema: Record<string, unknown>;
};

export type StageBundle = {
  model: string;
  system_prompt: string;
  user_prompt: string;
  schema: Record<string, unknown>;
  /** More than one call means the stage is planned one unit at a time, then combined. */
  calls?: StageCall[];
  combine?: "blueprint" | "review";
  /** Unit replies already stored. A retry skips these and continues with the next unit. */
  landed?: unknown[];
};

export type StageRequest = { stage: KcPipelineStage; unit: number | null };

export type StageEvent =
  | { type: "prompt"; label: string; instructions: string; prompt: string }
  | { type: "progress"; label: string; items: number }
  | { type: "retry"; label: string; message: string; kind: ProviderErrorKind; wait: number }
  | { type: "done"; pipeline: KcPipeline }
  | { type: "error"; message: string };

export type GenerateInput = {
  instructions: string;
  prompt: string;
  schema: Record<string, unknown>;
  maxOutputTokens: number;
  onPartial: (partial: unknown) => void;
};

export type StageDeps = {
  bundle: () => Promise<StageBundle>;
  generate: (input: GenerateInput) => Promise<unknown>;
  store: (result: unknown) => Promise<KcPipeline>;
  /** Store one finished unit before the next call. A later failure keeps it. */
  keep?: (part: unknown, index: number) => Promise<void>;
  /** Used by tests to record a busy-provider wait without sleeping. */
  wait?: (ms: number) => Promise<void>;
};

const STAGES: readonly string[] = ["brief", "blueprint", "unit", "review"];

export function isStage(value: unknown): value is KcPipelineStage {
  return typeof value === "string" && STAGES.includes(value);
}

export function stageLabel(stage: KcPipelineStage, unit: number | null, total = 0): string {
  if (stage === "brief") return "Brief";
  if (stage === "blueprint") return "Blueprint";
  if (stage === "review") return "Review";
  const number = (unit ?? 0) + 1;
  return total > 0 ? `Unit ${number} of ${total}` : `Unit ${number}`;
}

export function stageTitle(stage: KcPipelineStage, unit: number | null, total = 0): string {
  if (stage === "brief") return "Writing the course brief";
  if (stage === "blueprint") return "Planning the course blueprint";
  if (stage === "review") return "Reviewing the whole course";
  return `Writing ${stageLabel(stage, unit, total).toLowerCase()}`;
}

export class StageError extends Error {
  readonly stage: KcPipelineStage;
  readonly unit: number | null;

  constructor(message: string, request: StageRequest) {
    super(message);
    this.name = "StageError";
    this.stage = request.stage;
    this.unit = request.unit;
  }
}

function componentsIn(grouped: unknown): number {
  const rows = Array.isArray(grouped) ? grouped : grouped && typeof grouped === "object" ? [grouped] : [];
  let items = 0;
  for (const row of rows) {
    if (!row || typeof row !== "object") continue;
    const inner = (row as Record<string, unknown>).components;
    if (Array.isArray(inner)) items += inner.length;
  }
  return items;
}

/** How many components the model has written so far. Shown as streaming progress. */
export function partialItems(partial: unknown): number {
  if (!partial || typeof partial !== "object") return 0;
  const record = partial as Record<string, unknown>;
  if ("units" in record || "unit" in record) return componentsIn(record.units ?? record.unit);
  // Outcomes arrive before units. They are not components, so the count stays put
  // until a component is written instead of falling back to 0 when units starts.
  if ("outcomes" in record && !("checks" in record) && !("revisions" in record)) {
    return Array.isArray(record.components) ? record.components.length : 0;
  }
  if (Array.isArray(record.components)) return record.components.length;
  let items = 0;
  for (const value of Object.values(record)) {
    if (Array.isArray(value)) items += value.length;
  }
  return items;
}

type ProgressMark = { items: number; label: string };

/** The blueprint count never moves backwards when the next unit or the units key starts. */
function emitProgress(emit: (event: StageEvent) => void, mark: ProgressMark, label: string, items: number) {
  if (items < mark.items) return;
  if (items === mark.items && (label === mark.label || items === 0)) return;
  mark.items = items;
  mark.label = label;
  emit({ type: "progress", label, items });
}

/** The streaming line. A blueprint counts components, and a retry says so. */
export function progressLine(label: string, items: number): string {
  if (label.startsWith("Blueprint")) {
    const noun = items === 1 ? "component" : "components";
    return `${label}: ${items} ${noun} so far`;
  }
  return `${label}: ${items} so far`;
}

function noted(prompt: string, note: string): string {
  return note ? `${prompt}\n${note}` : prompt;
}

const REVIEW_CHECKS = ["gaps", "overlap", "jumps", "capstone", "outcomes", "reading_level"];
const REVIEW_RANK: Record<string, number> = { ok: 0, fixed: 1, issue: 2 };

function callsOf(bundle: StageBundle): StageCall[] {
  if (bundle.calls && bundle.calls.length > 1) return bundle.calls;
  return [{ system_prompt: bundle.system_prompt, user_prompt: bundle.user_prompt, schema: bundle.schema }];
}

/** Unit plans from separate calls become one blueprint the store already accepts. */
export function combineBlueprint(parts: unknown[]): { outcomes: string[]; units: unknown[] } {
  const units: unknown[] = [];
  let outcomes: string[] = [];
  for (const part of parts) {
    if (!part || typeof part !== "object") throw new Error("The model reply could not be read.");
    const row = part as Record<string, unknown>;
    if (!outcomes.length && Array.isArray(row.outcomes)) outcomes = row.outcomes.map((item) => String(item));
    if (!row.unit || typeof row.unit !== "object") throw new Error("Each unit needs a title and components.");
    units.push(row.unit);
  }
  if (!units.length) throw new Error("Return at least one unit.");
  return { outcomes, units };
}

/** Per-unit reviews become the one check record the course stores. */
export function combineReview(parts: unknown[]): {
  checks: { name: string; result: string; note: string }[];
  outcomes: unknown;
  revisions: unknown[];
  additions: unknown[];
} {
  const found = new Map<string, { name: string; result: string; note: string }>();
  const revisions: unknown[] = [];
  const additions: unknown[] = [];
  let outcomes: unknown = null;
  for (const part of parts) {
    if (!part || typeof part !== "object") throw new Error("The model reply could not be read.");
    const row = part as Record<string, unknown>;
    if (!Array.isArray(row.checks)) throw new Error("Return every check.");
    for (const item of row.checks) {
      if (!item || typeof item !== "object") continue;
      const check = item as Record<string, unknown>;
      const name = String(check.name || "");
      const result = String(check.result || "");
      if (!REVIEW_CHECKS.includes(name) || !(result in REVIEW_RANK)) continue;
      const note = String(check.note || "").trim();
      const previous = found.get(name);
      if (!previous) {
        found.set(name, { name, result, note });
        continue;
      }
      const winner = REVIEW_RANK[result] > REVIEW_RANK[previous.result] ? result : previous.result;
      found.set(name, { name, result: winner, note: [previous.note, note].filter(Boolean).join(" ") });
    }
    if (Array.isArray(row.revisions)) revisions.push(...row.revisions);
    if (Array.isArray(row.additions)) additions.push(...row.additions);
    if (outcomes == null && Array.isArray(row.outcomes)) outcomes = row.outcomes;
  }
  const missing = REVIEW_CHECKS.filter((name) => !found.has(name));
  if (missing.length) throw new Error(`Return every check. Missing: ${missing.join(", ")}.`);
  return {
    checks: REVIEW_CHECKS.map((name) => found.get(name) as { name: string; result: string; note: string }),
    outcomes,
    revisions,
    additions,
  };
}

function messageOf(error: unknown, fallback: string): string {
  return error instanceof Error && error.message ? error.message : fallback;
}

export type ModelAttempt = {
  /** `note` is empty on the first try. A rejected reply puts the reason here for the next try. */
  generate: (note: string) => Promise<unknown>;
  /** Used by tests to record a busy-provider wait without sleeping. */
  wait?: (ms: number) => Promise<void>;
  /** Lesson goals can need more than the usual two reply tries. */
  replyAttempts?: number;
};

/**
 * One model call with the three failure kinds.
 * A reply that fails a check is tried once more, and the reason is passed back in.
 * A busy provider or a dropped connection waits, then tries again, up to three tries.
 * A bad or missing key stops at once. That error is not passed back into the prompt.
 */
export async function runModelAttempt<T>(
  deps: ModelAttempt & { accept: (result: unknown) => Promise<T> },
  emit: (event: { type: "retry"; message: string; kind: ProviderErrorKind; wait: number }) => void,
): Promise<T> {
  let note = "";
  let last = "The model reply could not be read.";
  for (let attempt = 0; ; attempt += 1) {
    try {
      const result = await deps.generate(note);
      if (!result || typeof result !== "object") throw new Error("The model reply could not be read.");
      return await deps.accept(result);
    } catch (error) {
      const kind = providerErrorKind(error);
      const waitMs = providerRetryWait(kind, attempt, deps.replyAttempts ?? STAGE_ATTEMPTS);
      last = messageOf(error, last);
      if (waitMs == null) break;
      emit({ type: "retry", message: last, kind, wait: waitMs });
      note = kind === "reply" ? `The previous reply was rejected. ${last}` : "";
      await (deps.wait ?? defaultWait)(waitMs);
    }
  }
  throw new Error(last);
}

export function encodeEvent(event: StageEvent): string {
  return `${JSON.stringify(event)}\n`;
}

/**
 * Run one stage: get its prompt, call the model, store the result.
 * A reply that fails a check is tried once more, and the reason is added to the prompt.
 * A busy provider or a dropped connection waits, then tries again, up to three tries, without putting that error in the prompt.
 * A bad or missing key stops at once.
 * Nothing outside this stage runs again.
 */
export async function runStage(
  request: StageRequest,
  deps: StageDeps,
  emit: (event: StageEvent) => void,
  total = 0,
): Promise<KcPipeline> {
  const label = stageLabel(request.stage, request.unit, total);
  let bundle: StageBundle;
  try {
    bundle = await deps.bundle();
  } catch (error) {
    throw new StageError(messageOf(error, "The stage could not start."), request);
  }
  let note = "";
  let last = "The model reply could not be read.";
  const landedParts: unknown[] = [];
  let usedSaved = false;
  for (let attempt = 0; ; attempt += 1) {
    if (attempt > 0) {
      try {
        bundle = await deps.bundle();
      } catch {
        /* Keep the prompt already fetched and attach the corrected rejection below. */
      }
    }
    const calls = callsOf(bundle);
    const split = calls.length > 1;
    const mark: ProgressMark = { items: 0, label: "" };
    let carried = 0;
    try {
      if (!split) {
        const call = calls[0];
        const instructions = noted(call.system_prompt, note);
        emit({ type: "prompt", label: attempt ? `${label} (retry)` : label, instructions, prompt: call.user_prompt });
        const progressLabel = attempt ? `${label} (retry)` : label;
        const result = await deps.generate({
          instructions,
          prompt: call.user_prompt,
          schema: call.schema,
          maxOutputTokens: STAGE_TOKEN_LIMITS[request.stage],
          onPartial: (partial) => {
            emitProgress(emit, mark, progressLabel, partialItems(partial));
          },
        });
        if (!result || typeof result !== "object") throw new Error("The model reply could not be read.");
        return await deps.store(result);
      }
      if (!usedSaved) {
        const saved = Array.isArray(bundle.landed) ? bundle.landed : [];
        for (const part of saved) {
          if (!part || typeof part !== "object" || landedParts.length >= calls.length) break;
          landedParts.push(part);
        }
        usedSaved = true;
      }
      const blueprint = request.stage === "blueprint";
      if (blueprint) {
        for (const part of landedParts) carried += partialItems(part);
      }
      for (let index = landedParts.length; index < calls.length; index += 1) {
        const call = calls[index];
        const callLabel = call.label || label;
        const instructions = noted(call.system_prompt, note);
        const progressLabel = attempt ? `${callLabel} (retry)` : callLabel;
        const callMark = blueprint ? mark : { items: 0, label: "" };
        emit({
          type: "prompt",
          label: progressLabel,
          instructions,
          prompt: call.user_prompt,
        });
        const result = await deps.generate({
          instructions,
          prompt: call.user_prompt,
          schema: call.schema,
          maxOutputTokens: STAGE_TOKEN_LIMITS.unit,
          onPartial: (partial) => {
            const base = blueprint ? carried : 0;
            emitProgress(emit, callMark, progressLabel, base + partialItems(partial));
          },
        });
        if (!result || typeof result !== "object") throw new Error("The model reply could not be read.");
        if (deps.keep) await deps.keep(result, index);
        if (blueprint) carried += partialItems(result);
        landedParts.push(result);
      }
      const combined = bundle.combine === "review" ? combineReview(landedParts) : combineBlueprint(landedParts);
      return await deps.store(combined);
    } catch (error) {
      const kind = providerErrorKind(error);
      const waitMs = providerRetryWait(kind, attempt);
      last = messageOf(error, last);
      if (split && landedParts.length >= calls.length) landedParts.length = 0;
      if (waitMs == null) break;
      emit({ type: "retry", label, message: last, kind, wait: waitMs });
      note = kind === "reply" ? `The previous reply was rejected. ${last}` : "";
      await (deps.wait ?? defaultWait)(waitMs);
    }
  }
  throw new StageError(last, request);
}
