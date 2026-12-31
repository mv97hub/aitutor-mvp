import {
  CHALLENGE_APPETITE_OPTIONS,
  COMMUNICATION_TONE_OPTIONS,
  EXPLANATION_STYLE_OPTIONS,
  GRADE_BAND_OPTIONS,
  INTEREST_TAG_OPTIONS,
  gradeBandForAge,
} from "./kc-layer-fields.ts";
import type { KcTutorCourse } from "./kc.ts";
import { DEFAULT_KC_MODEL, kcModel } from "./kc-models.ts";
import type { SpeechMode, Student, TutorProfile } from "./types.ts";

export const SPEECH_MODE_SELECT_OPTIONS: ReadonlyArray<readonly [SpeechMode, string]> = [
  ["two_way", "Two-Way Voice (Default)"],
  ["listen_only", "Read-Aloud Only (No Mic)"],
  ["off", "Off"],
];

export function normalizeSpeechModeValue(raw: string | undefined | null): SpeechMode {
  if (raw === "listen_only" || raw === "off") return raw;
  return "two_way";
}

/** Keep these thresholds aligned with apps/api/app/learn_stars.py. Stars follow outcome depth. */
export const EXPLORER_RANKS = [
  { level: 1, rank: "Curious Spark", floor: 0 },
  { level: 2, rank: "Concept Builder", floor: 75 },
  { level: 3, rank: "Discovery Navigator", floor: 250 },
  { level: 4, rank: "Grand Scholar", floor: 600 },
] as const;

export const GRADE_SHORT: Record<string, string> = {
  early_elementary: "Grades K–2",
  upper_elementary: "Grades 3–5",
  middle_school: "Grades 6–8",
  high_school: "Grades 9–12",
  adult: "Adult (18+)",
};

export const EXPLANATION_SHORT: Record<string, string> = {
  concrete_examples: "Concrete examples",
  story_and_analogy: "Stories & analogies",
  step_by_step: "Step-by-step",
  visual_spatial: "Visual pictures",
  pattern_and_rule: "Patterns & rules",
};

export const CHALLENGE_SHORT: Record<string, string> = {
  needs_reassurance: "Needs reassurance",
  steady: "Steady",
  loves_a_challenge: "Loves a challenge",
};

export const TONE_SHORT: Record<string, string> = {
  warm_and_encouraging: "Warm & encouraging",
  playful_and_curious: "Playful & curious",
  calm_and_gentle: "Calm & gentle",
  direct_and_matter_of_fact: "Direct",
};

export const CHILD_STATUSES = ["Mastered", "Completed", "In Progress", "Up Next", "Locked"] as const;

export type ChildDraft = {
  name: string;
  age: string;
  grade_band: string;
  reading_level: string;
  response_length: string;
  expression_style: string;
  explanation_style: string;
  challenge_appetite: string;
  communication_tone: string;
  learning_support: string;
  interest_tags: string[];
  interests: string;
  avatar_preset: string;
  avatar_url: string;
  tutor_model: string;
  speech_mode?: SpeechMode;
};

export type LearnerCard = {
  student: Student;
  in_progress_course_count: number;
  stars: number;
  explorer_level: number;
  explorer_rank: string;
  explorer_floor: number;
  explorer_next: number | null;
  explorer_percent: number;
};

export function explorerFor(stars: number): {
  explorer_level: number;
  explorer_rank: string;
  explorer_floor: number;
  explorer_next: number | null;
  explorer_percent: number;
} {
  const safe = Math.max(0, Math.floor(stars || 0));
  let level: number = EXPLORER_RANKS[0].level;
  let rank: string = EXPLORER_RANKS[0].rank;
  let floor: number = EXPLORER_RANKS[0].floor;
  let next: number | null = EXPLORER_RANKS[1].floor;
  EXPLORER_RANKS.forEach((item, index) => {
    if (safe >= item.floor) {
      level = item.level;
      rank = item.rank;
      floor = item.floor;
      next = index + 1 < EXPLORER_RANKS.length ? EXPLORER_RANKS[index + 1].floor : null;
    }
  });
  const percent = next == null ? 100 : Math.min(100, Math.floor(((safe - floor) * 100) / Math.max(next - floor, 1)));
  return {
    explorer_level: level,
    explorer_rank: rank,
    explorer_floor: floor,
    explorer_next: next,
    explorer_percent: percent,
  };
}

export function initials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return "?";
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return `${parts[0][0] ?? ""}${parts[1][0] ?? ""}`.toUpperCase();
}

export function interestLabel(id: string): string {
  return INTEREST_TAG_OPTIONS.find(([key]) => key === id)?.[1] ?? id;
}

export function gradeLabel(band: string | undefined): string {
  return GRADE_BAND_OPTIONS.find(([id]) => id === band)?.[1] ?? GRADE_SHORT[band || ""] ?? "Grade band";
}

export function gradePill(age: number | null | undefined, band: string | undefined): string {
  const short = GRADE_SHORT[band || ""] ?? "Grade band";
  if (age == null) return short;
  return `Age ${age} · ${short}`;
}

/** Never surface the technical mastery word on a child screen. */
export function displayChildStatus(label: string | undefined, status?: string, mastery?: string): string {
  if (label && CHILD_STATUSES.includes(label as (typeof CHILD_STATUSES)[number]) && !/fragile/i.test(label)) {
    return label;
  }
  if (status === "completed" && mastery === "known") return "Mastered";
  if (status === "completed" || mastery === "fragile" || status === "fragile") return "Completed";
  if (status === "in_progress") return "In Progress";
  if (status === "locked") return "Locked";
  return "Up Next";
}

export function blankChildDraft(): ChildDraft {
  return {
    name: "",
    age: "10",
    grade_band: gradeBandForAge(10),
    reading_level: "on_grade",
    response_length: "balanced",
    expression_style: "short_phrases",
    explanation_style: "concrete_examples",
    challenge_appetite: "steady",
    communication_tone: "warm_and_encouraging",
    learning_support: "none",
    interest_tags: [],
    interests: "",
    avatar_preset: "",
    avatar_url: "",
    tutor_model: DEFAULT_KC_MODEL,
    speech_mode: "two_way",
  };
}

export function draftFromStudent(student: Student): ChildDraft {
  const cp = student.child_profile;
  const age = student.age ?? 10;
  return {
    name: student.display_name,
    age: String(age),
    grade_band: cp?.grade_band || student.grade_band || gradeBandForAge(age),
    reading_level: cp?.reading_level || student.reading_level || "on_grade",
    response_length: cp?.response_length || student.response_length || "balanced",
    expression_style: cp?.expression_style || student.expression_style || "short_phrases",
    explanation_style: cp?.explanation_style || student.explanation_style || student.modality || "concrete_examples",
    challenge_appetite: cp?.challenge_appetite || student.challenge_appetite || "steady",
    communication_tone: cp?.communication_tone || student.communication_tone || "warm_and_encouraging",
    learning_support: cp?.learning_support || student.learning_support || "none",
    interest_tags: [...(cp?.interest_tags || student.interest_tags || [])].slice(0, 4),
    interests: cp?.interests || (student.interests || []).join(", "),
    avatar_preset: cp?.avatar_preset || "",
    avatar_url: cp?.avatar_url || "",
    tutor_model: kcModel(student.tutor_model || cp?.tutor_model),
    speech_mode: normalizeSpeechModeValue(student.speech_mode || cp?.speech_mode),
  };
}

export function childDraftError(draft: ChildDraft): string | null {
  if (!draft.name.trim()) return "Name is required.";
  const age = Number(draft.age);
  if (!Number.isInteger(age) || age < 4 || age > 120) return "Age must be from 4 to 120.";
  return null;
}

/** Gray circle is stored blank so a child who never picks an icon still shows initials. */
export function withChildAvatarPreset(draft: ChildDraft, preset: string): ChildDraft {
  const trimmed = preset.trim();
  return {
    ...draft,
    avatar_preset: !trimmed || trimmed === "default_circle" ? "" : trimmed,
    avatar_url: "",
  };
}

export function withChildAvatarUrl(draft: ChildDraft, url: string | null): ChildDraft {
  return { ...draft, avatar_url: url ?? "" };
}

/**
 * An icon click emits a preset change and then a URL clear. Each step has to
 * see the draft from the step before it, or the URL clear puts the old preset back.
 */
export function childAvatarAfterIconClick(draft: ChildDraft, preset: string): ChildDraft {
  return withChildAvatarUrl(withChildAvatarPreset(draft, preset), null);
}

export function childWriteBody(draft: ChildDraft, opts: { includeName: boolean }) {
  const age = Number(draft.age);
  const favorites = draft.interests.trim().slice(0, 120);
  const tags = draft.interest_tags.slice(0, 4);
  const tutorModel = kcModel(draft.tutor_model);
  const speechMode = normalizeSpeechModeValue(draft.speech_mode);
  const profile = {
    grade_band: draft.grade_band || gradeBandForAge(age),
    reading_level: draft.reading_level || "on_grade",
    response_length: draft.response_length || "balanced",
    expression_style: draft.expression_style || "short_phrases",
    explanation_style: draft.explanation_style || "concrete_examples",
    challenge_appetite: draft.challenge_appetite || "steady",
    communication_tone: draft.communication_tone || "warm_and_encouraging",
    learning_support: draft.learning_support || "none",
    interest_tags: tags,
    interests: favorites,
    avatar_preset: draft.avatar_preset,
    avatar_url: draft.avatar_url.trim(),
    tutor_model: tutorModel,
    speech_mode: speechMode,
  };
  const interests = favorites
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean);
  const body: Record<string, unknown> = {
    age,
    grade_band: profile.grade_band,
    reading_level: profile.reading_level,
    response_length: profile.response_length,
    expression_style: profile.expression_style,
    explanation_style: profile.explanation_style,
    modality: profile.explanation_style,
    challenge_appetite: profile.challenge_appetite,
    communication_tone: profile.communication_tone,
    learning_support: profile.learning_support,
    interest_tags: tags,
    interests,
    tutor_model: tutorModel,
    speech_mode: speechMode,
    child_profile: profile,
  };
  if (opts.includeName) body.display_name = draft.name.trim();
  return body;
}

export function courseMinutes(course: { minutes?: number | null; component_count?: number }): number {
  if (course.minutes && course.minutes > 0) return course.minutes;
  return Math.max(course.component_count ?? 1, 1) * 4;
}

export function sumStars(courses: KcTutorCourse[]): number {
  return courses.reduce((total, course) => total + (course.stars ?? 0), 0);
}

export function explanationChoices(): [string, string][] {
  return EXPLANATION_STYLE_OPTIONS.map(([id]) => [id, EXPLANATION_SHORT[id] ?? id]);
}

export function challengeChoices(): [string, string][] {
  return CHALLENGE_APPETITE_OPTIONS.map(([id]) => [id, CHALLENGE_SHORT[id] ?? id]);
}

export function toneChoices(): [string, string][] {
  return COMMUNICATION_TONE_OPTIONS.map(([id]) => [id, TONE_SHORT[id] ?? id]);
}

export function learnCoursePath(
  studentId: string,
  courseId: string,
  extra?: { session?: string; kc?: string },
): string {
  const params = new URLSearchParams();
  if (extra?.session) params.set("session", extra.session);
  if (extra?.kc && !extra.session) params.set("kc", extra.kc);
  const query = params.toString();
  const path = `/learn/${studentId}/course/${courseId}`;
  return query ? `${path}?${query}` : path;
}

export function topicStars(unit: {
  depth_rungs?: number;
  shown_outcomes?: number;
  completed_blocks?: number;
  first_try_outcomes_count?: number;
  first_try_blocks_count?: number;
  status?: string;
  mastery?: string;
  helped_outcomes_count?: number;
  revealed_blocks_count?: number;
}): number {
  const depth = unit.depth_rungs ?? unit.shown_outcomes ?? unit.completed_blocks ?? 0;
  const first = unit.first_try_outcomes_count ?? unit.first_try_blocks_count ?? 0;
  const finished = unit.status === "completed" ? 1 : 0;
  const helped = unit.helped_outcomes_count ?? unit.revealed_blocks_count ?? 0;
  const crown = finished && unit.mastery === "known" && helped === 0 ? 1 : 0;
  return depth * 10 + first * 5 + finished * 25 + crown * 15;
}

export function starBurst(
  knownIds: string[],
  blocks: { id: string; status: string; outcome?: string | null; attempts?: number }[],
): { award: number; firstTry: boolean; revealed: boolean; seen: string[] } {
  const seen = [...knownIds];
  let award = 0;
  let firstTry = false;
  for (const block of blocks) {
    if (block.status !== "completed" || seen.includes(block.id)) continue;
    seen.push(block.id);
    award += 10;
    if (block.outcome === "passed" && (block.attempts ?? 0) <= 1) {
      award += 5;
      firstTry = true;
    }
  }
  return { award, firstTry, revealed: blocks.some((block) => !knownIds.includes(block.id) && block.status === "completed" && block.outcome === "revealed"), seen };
}

export function friendlyStrength(text: string | undefined): string {
  const value = (text || "").trim();
  if (!value || /fragile|reveal|fail/i.test(value)) return "You finished this topic.";
  return value;
}

export type CrownTier = "none" | "silver_guided" | "gold_independent";

export function isTopicLocked(unit: {
  child_status?: string;
  status?: string;
  mastery?: string;
}): boolean {
  return displayChildStatus(unit.child_status, unit.status, unit.mastery) === "Locked";
}

/** Every course topic can be opened. Locked still means "not reached yet". */
export function canSelectTopic(_unit?: {
  child_status?: string;
  status?: string;
  mastery?: string;
}): boolean {
  return true;
}

/** Learner path copy: only the next unfinished topic says Up Next. Later topics stay unlabeled. */
export function learnerTopicStatus(
  label: string | undefined,
  status?: string,
  mastery?: string,
  recommended = false,
): string {
  const shown = displayChildStatus(label, status, mastery);
  if (shown === "Mastered" || shown === "Completed" || shown === "In Progress") return shown;
  return recommended ? "Up Next" : "";
}

export function topicIsFinished(unit: {
  status?: string;
  child_status?: string;
  mastery?: string;
}): boolean {
  if (unit.status === "completed") return true;
  const label = displayChildStatus(unit.child_status, unit.status, unit.mastery);
  return label === "Mastered" || label === "Completed";
}

/** First unfinished topic in course order. A later in-progress jump does not win. */
export function firstUnfinishedTopic<T extends { id: string; patch?: boolean; status?: string; child_status?: string; mastery?: string }>(
  units: T[],
  exceptId?: string,
): T | null {
  return (
    units.find((unit) => !unit.patch && unit.id !== exceptId && !topicIsFinished(unit)) ?? null
  );
}

export function crownTierForUnit(unit: {
  status?: string;
  mastery?: string;
  revealed_blocks_count?: number;
}): CrownTier {
  if (unit.status !== "completed") return "none";
  if (unit.mastery === "known" && (unit.revealed_blocks_count ?? 0) === 0) {
    return "gold_independent";
  }
  return "silver_guided";
}

export function patchCardsForProgress<T extends { role: string }>(
  progress: { cards?: T[] } | null | undefined,
): T[] {
  return (progress?.cards ?? []).filter((card) => card.role === "patch");
}

/** Kinder Desktop 1.6.3 `<webview>` URL fence: learner links must stay inside `/learn/<studentId>/*` or `/learn-mobile/<studentId>/*`. */
export function isLearnerHrefInFence(href: string, studentId: string): boolean {
  const clean = (href || "").trim();
  if (!clean || !studentId) return false;
  const escaped = studentId.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const pattern = new RegExp(`^/(?:learn|learn-mobile)/${escaped}(?:[/?#].*)?$`);
  return pattern.test(clean);
}

export function stageBarPercent(session: {
  status?: string;
  stage_completion_pct?: number;
  completion_pct?: number;
  items?: { core_shown?: number; core_total?: number } | null;
}): number {
  if (session.status === "completed") return 100;
  if (typeof session.stage_completion_pct === "number") {
    return Math.max(0, Math.min(100, Math.round(session.stage_completion_pct)));
  }
  const total = session.items?.core_total ?? 0;
  const shown = session.items?.core_shown ?? 0;
  if (total > 0) return Math.max(0, Math.min(100, Math.round((100 * shown) / total)));
  return Math.max(0, Math.min(100, Math.round(session.completion_pct ?? 0)));
}

export function fastTrackToastLabel(delta: number): string | null {
  if (!Number.isFinite(delta) || delta <= 0) return null;
  const count = Math.floor(delta);
  const noun = count === 1 ? "redundant check" : "redundant checks";
  return `⚡ Fast-Tracked! Skipped ${count} ${noun} · +${count * 10} ★`;
}

export function advanceWarmupIndex(
  total: number,
  currentIndex: number,
): { nextIndex: number; allDone: boolean; counterLabel: string } {
  const safeTotal = Math.max(0, Math.floor(total));
  const nextIndex = Math.max(0, Math.floor(currentIndex)) + 1;
  if (safeTotal === 0 || nextIndex >= safeTotal) {
    return {
      nextIndex: safeTotal,
      allDone: true,
      counterLabel: "All warmups complete!",
    };
  }
  return {
    nextIndex,
    allDone: false,
    counterLabel: `Warmup ${nextIndex + 1} of ${safeTotal}`,
  };
}

export function trophyHomeHref(homeHref: string, courseId: string): string {
  const base = (homeHref || "/learn").split("?")[0];
  return `${base}?trophy=${encodeURIComponent(courseId)}`;
}

export function blindExamHref(
  basePath: string,
  studentId: string,
  courseId: string,
  phase: "pre" | "post",
): string {
  const normalized = basePath === "/learn-mobile" ? "/learn" : basePath;
  return `${normalized}/${studentId}/course/${courseId}/exam?phase=${phase}`;
}

export function learnStagePath(
  basePath: string,
  studentId: string,
  courseId: string,
  kcId: string,
  sessionId?: string,
): string {
  const path = `${basePath}/${studentId}/course/${courseId}/stage/${kcId}`;
  if (!sessionId) return path;
  return `${path}?session=${encodeURIComponent(sessionId)}`;
}

const S_CURVE_OFFSETS = [0, 46, 58, 0, -46, -58] as const;

export function stoneHorizontalOffsetPx(index: number): number {
  const safe = Math.max(0, Math.floor(index));
  return S_CURVE_OFFSETS[safe % S_CURVE_OFFSETS.length];
}

export function resolveCourseTutor(
  profiles: TutorProfile[],
  courseTutor?: { id?: string; name?: string; avatar_preset?: string; avatar_url?: string | null } | null,
  preferredId?: string | null,
): TutorProfile {
  const targetId = courseTutor?.id || preferredId || "";
  const found =
    profiles.find((p) => p.id === targetId || p.slug === targetId) ??
    profiles.find((p) => p.is_default || p.id === "default");
  if (found) return found;
  return {
    id: courseTutor?.id || "default",
    name: courseTutor?.name || "Tutor",
    slug: "default",
    description: "Your guide for this course.",
    avatar_preset: courseTutor?.avatar_preset || "default_circle",
    avatar_url: courseTutor?.avatar_url ?? null,
    is_default: true,
    instructive: 3,
    persona: "coach",
    vocabulary_register: "adaptive_to_child",
    interest_weaving: "subtle_natural",
    voice_override: false,
    metaphors: "everyday",
    sidekick: "none",
    struggle_window: "standard",
    anti_spoiler: true,
    one_question: true,
    stay_on_course: true,
    growth_praise: true,
    misconception_policy: "explain_and_retry_once",
    self_explanation: true,
    enrichment: "on_request",
  };
}

export function findFrontierStoneId(
  units: { stones: { id: string; stone_type: string; child_status: string; status?: string }[] }[],
): string | null {
  const all = units.flatMap((u) => u.stones);
  const next = all.find((s) => {
    if (s.stone_type === "pre_exam" || s.stone_type === "post_exam") return false;
    if (s.status === "completed") return false;
    return s.child_status !== "Mastered" && s.child_status !== "Completed";
  });
  return next?.id ?? null;
}

export function splitPassageIntoParagraphSentences(
  passageText: string,
): { paragraphNumber: number; sentences: string[] }[] {
  const rawParagraphs = (passageText || "")
    .split(/\n\s*\n/)
    .map((block) => block.trim())
    .filter(Boolean);
  return rawParagraphs.map((para, idx) => {
    const matches = para.match(/[^.!?]+[.!?]+(?:["”'])?|[^.!?]+$/g) ?? [para];
    const sentences = matches.map((s) => s.trim()).filter(Boolean);
    return {
      paragraphNumber: idx + 1,
      sentences,
    };
  });
}

export function rungBadgeForBlock(
  blockType: string,
  substep = "",
): { rung: 1 | 2 | 3 | 4; label: string; hardExercise: boolean } {
  const btype = (blockType || "").trim();
  const sub = (substep || "").trim();
  if (btype === "curiosity" || btype === "explanation") {
    return { rung: 1, label: "Rung 1 · Explore & Notice", hardExercise: false };
  }
  if (btype === "mcq" || (btype === "case_study" && sub === "predict") || (btype === "passage_ela" && sub === "central_idea")) {
    return { rung: 2, label: "Rung 2 · Quick Check", hardExercise: false };
  }
  if (
    btype === "teach_back" ||
    btype === "socratic" ||
    (btype === "case_study" && sub === "transfer") ||
    (btype === "passage_ela" && sub === "craft_or_inference")
  ) {
    return { rung: 4, label: "🧠 Deep Thinking · Own Words", hardExercise: true };
  }
  return { rung: 3, label: "Rung 3 · Guided Practice", hardExercise: false };
}

export function visibleHabitSurfaces(summary: {
  days_1_to_7_clean_mode: boolean;
  ready_sleep_chests?: unknown[];
  repair_eligible?: boolean;
}) {
  const clean = Boolean(summary.days_1_to_7_clean_mode);
  return {
    showBronzeQuest: true,
    showSilverGoldQuests: !clean,
    showWorkshop: !clean,
    showMonthlyBadge: !clean,
    showSleepChest: (summary.ready_sleep_chests?.length ?? 0) > 0,
    showRepairPrompt: Boolean(summary.repair_eligible),
  };
}

export function householdCoopPercent(coop: {
  completed_units: number;
  weekly_target: number;
}): number {
  const target = Math.max(1, Math.floor(coop.weekly_target || 1));
  const done = Math.max(0, Math.floor(coop.completed_units || 0));
  return Math.min(100, Math.round((done / target) * 100));
}

export type WindingTrailSegment = {
  d: string;
  completed: boolean;
};

export function buildWindingTrailSegments(
  stones: { offsetPx: number; completed: boolean }[],
  centerX = 160,
  rowSpacing = 182,
  topOffset = 78,
): WindingTrailSegment[] {
  if (stones.length < 2) return [];
  const segments: WindingTrailSegment[] = [];
  for (let i = 0; i < stones.length - 1; i += 1) {
    const a = stones[i];
    const b = stones[i + 1];
    const x1 = centerX + a.offsetPx;
    const y1 = topOffset + i * rowSpacing;
    const x2 = centerX + b.offsetPx;
    const y2 = topOffset + (i + 1) * rowSpacing;
    const midY = (y1 + y2) / 2;
    segments.push({
      d: `M ${x1} ${y1} C ${x1} ${midY}, ${x2} ${midY}, ${x2} ${y2}`,
      completed: Boolean(a.completed && b.completed),
    });
  }
  return segments;
}

export function activeCosmeticClasses(unlockedCosmetics: string[] | null | undefined): {
  avatarFrameClass: string;
  pathTrailClass: string;
} {
  const list = Array.isArray(unlockedCosmetics) ? unlockedCosmetics : [];
  let avatarFrameClass = "";
  let pathTrailClass = "";
  for (const item of list) {
    if (item === "frame_botanical") avatarFrameClass = "dfa-frame-botanical";
    if (item === "frame_starlight") avatarFrameClass = "dfa-frame-starlight";
    if (item === "trail_aurora") pathTrailClass = "dfa-trail-aurora";
  }
  return { avatarFrameClass, pathTrailClass };
}

export type CheckFeedbackSheetModel = {
  tone: "gold" | "teal" | "amber";
  headline: string;
  detail: string;
  award: number;
  showFollowUpAction: boolean;
};

export function buildCheckFeedbackSheet(burst: {
  award: number;
  firstTry: boolean;
  revealed: boolean;
  fastTrackMessage?: string | null;
}): CheckFeedbackSheetModel {
  if (burst.fastTrackMessage) {
    return {
      tone: "gold",
      headline: "⚡ Fast-Tracked!",
      detail: burst.fastTrackMessage,
      award: burst.award,
      showFollowUpAction: true,
    };
  }
  if (burst.firstTry && !burst.revealed) {
    return {
      tone: "gold",
      headline: `★ First-Try Pass! +${burst.award} Stars`,
      detail: "Crisp independent thinking — ready for the next step.",
      award: burst.award,
      showFollowUpAction: true,
    };
  }
  if (!burst.revealed) {
    return {
      tone: "teal",
      headline: `✦ Hard Recovery! +${burst.award} Stars`,
      detail: "You worked through the tricky part in your own words — that builds durable memory!",
      award: burst.award,
      showFollowUpAction: true,
    };
  }
  return {
    tone: "amber",
    headline: `🧭 Guided Walkthrough Complete`,
    detail: "We unpacked this step together. You can ask a follow-up or keep moving forward.",
    award: burst.award,
    showFollowUpAction: true,
  };
}

export function evaluateDraftConceptCoverage(
  requiredConcepts: string[],
  draftText: string,
): { concept: string; covered: boolean }[] {
  const lower = (draftText || "").toLowerCase();
  const draftTokens = new Set((lower.match(/[a-z0-9]{3,}/g) ?? []).map((t) => t.slice(0, 5)));
  return requiredConcepts.map((concept) => {
    const clean = concept.trim();
    if (!clean) return { concept: clean, covered: false };
    const cLower = clean.toLowerCase();
    if (lower.includes(cLower)) return { concept: clean, covered: true };
    const words = (cLower.match(/[a-z0-9]{3,}/g) ?? []).filter((w) => !["the", "and", "for", "with", "that"].includes(w));
    if (words.length === 0) return { concept: clean, covered: false };
    const hits = words.filter((w) => lower.includes(w) || draftTokens.has(w.slice(0, 5))).length;
    const needed = words.length <= 2 ? words.length : Math.ceil(words.length * 0.65);
    return { concept: clean, covered: hits >= needed };
  });
}

export function sentenceStartersForRung4(blockType: string): string[] {
  if (blockType === "teach_back") {
    return [
      "Here is why: ",
      "The key reason is ",
      "For example, ",
      "Because of this, ",
    ];
  }
  return [
    "From one view, ",
    "On the other hand, ",
    "The key evidence is ",
    "A fair balance is ",
  ];
}

export const STAR_TOOLTIP =
  "10 stars for each finished block, 5 extra for a first-try pass, 25 for a finished topic, and 15 more when a topic is mastered with no reveals.";

function stepHeading(
  step: number,
  counted: number,
  block: { type_label?: string; short_title?: string } | undefined,
): string {
  const label = (block?.type_label || "").trim();
  const short = (block?.short_title || "").trim();
  const named = label ? `Step ${step + 1} of ${counted} — ${label}` : `Step ${step + 1} of ${counted}`;
  return short ? `${named} — ${short}` : named;
}

export function blockStepDivider(
  previousStep: number | undefined,
  step: number | undefined,
  blocks?: { index: number; type_label?: string; short_title?: string }[],
  totalBlocks?: number,
): string | null {
  if (step === undefined) return null;
  const counted = totalBlocks && totalBlocks > 0 ? totalBlocks : Math.max(step + 1, blocks?.length ?? 0);
  const heading = stepHeading(step, counted, blocks?.find((block) => block.index === step));
  if (previousStep === undefined) return step === 0 ? heading : null;
  if (step <= previousStep) return null;
  return `Step ${previousStep + 1} complete · Up next: ${heading}`;
}

type StepLine = { role: string; step?: number };

/**
 * A chip sits above the first tutor line of a step.
 * A learner line can already carry the next step before the reply that finished the old one is saved.
 * That line does not open the chip. The chip waits for the tutor line of the new step.
 */
export function lessonStepDivider(
  messages: StepLine[],
  index: number,
  blocks?: { index: number; type_label?: string; short_title?: string }[],
  totalBlocks?: number,
): string | null {
  const message = messages[index];
  if (!message) return null;
  if (message.role !== "assistant") {
    if (index !== 0) return null;
    return blockStepDivider(undefined, message.step ?? 0, blocks, totalBlocks);
  }
  if (index === 0) return blockStepDivider(undefined, message.step ?? 0, blocks, totalBlocks);
  let previousStep: number | undefined;
  for (let cursor = index - 1; cursor >= 0; cursor -= 1) {
    const earlier = messages[cursor];
    if (earlier?.role === "assistant") {
      previousStep = earlier.step;
      break;
    }
  }
  return blockStepDivider(previousStep, message.step, blocks, totalBlocks);
}

export type ChoiceOption = { id: string; text: string };

export type HeldChoiceCard = {
  anchorId: string;
  prompt: string;
  choices: ChoiceOption[];
  selectedIds: string[];
  note: string;
};

const CHOICE_OPTION_LINE = /^([A-Za-z0-9][\w-]*)\.\s+(\S.*)$/;

/**
 * A stored choice answer is the selected label, then the options that were on the card.
 * Grading still reads that line. The lesson shows it on the card, not as a chat bubble.
 */
export function storedChoiceAnswer(content: string): { selected: string; choices: ChoiceOption[] } | null {
  const lines = content.split("\n").map((line) => line.trim()).filter(Boolean);
  if (lines.length < 3) return null;
  const selected = lines[0];
  const choices: ChoiceOption[] = [];
  for (let index = 1; index < lines.length; index += 1) {
    const match = CHOICE_OPTION_LINE.exec(lines[index] ?? "");
    if (!match) break;
    choices.push({ id: match[1] ?? "", text: match[2] ?? "" });
  }
  if (choices.length < 2) return null;
  if (!choices.some((choice) => choice.text === selected)) return null;
  return { selected, choices };
}

export function isChoiceSelectionMessage(content: string): boolean {
  return storedChoiceAnswer(content) !== null;
}

function selectedChoiceLabel(card: HeldChoiceCard): string {
  const labels = card.selectedIds.map((id) => card.choices.find((choice) => choice.id === id)?.text ?? id);
  return labels.join(", ");
}

function selectionTranscript(card: HeldChoiceCard): string {
  const label = selectedChoiceLabel(card);
  const note = card.note.trim();
  return note ? `${label}\n${note}` : label;
}

/** Cards the learner already picked, including ones rebuilt after a reload. */
export function choiceCardsForThread(
  messages: { id: string; role: string; content: string }[],
  held: HeldChoiceCard[],
): HeldChoiceCard[] {
  const cards = held.map((card) => ({ ...card, choices: card.choices.map((choice) => ({ ...choice })) }));
  for (let index = 0; index < messages.length; index += 1) {
    const message = messages[index];
    if (!message || message.role !== "user") continue;
    const stored = storedChoiceAnswer(message.content);
    if (!stored) continue;
    if (cards.some((card) => selectedChoiceLabel(card) === stored.selected)) continue;
    let anchorId = "";
    for (let cursor = index - 1; cursor >= 0; cursor -= 1) {
      const earlier = messages[cursor];
      if (earlier?.role === "assistant") {
        anchorId = earlier.id;
        break;
      }
    }
    const chosen = stored.choices.find((choice) => choice.text === stored.selected);
    cards.push({
      anchorId: anchorId || message.id,
      prompt: "",
      choices: stored.choices,
      selectedIds: chosen ? [chosen.id] : [],
      note: "",
    });
  }
  return cards;
}

/** The optimistic line that repeats a choice label. It is not a second student bubble. */
export function suppressChoiceEcho(
  pending: string,
  messages: { role: string; content: string }[],
  held: HeldChoiceCard[],
): boolean {
  const text = pending.trim();
  if (!text) return false;
  if (held.some((card) => selectionTranscript(card) === text || selectedChoiceLabel(card) === text)) return true;
  return messages.some((message) => message.role === "user" && storedChoiceAnswer(message.content)?.selected === text);
}

type ThreadLine = { id: string; role: string; content: string; step?: number };

export type LessonThreadEntry =
  | { kind: "chip"; id: string; text: string }
  | { kind: "bubble"; id: string }
  | { kind: "choice"; card: HeldChoiceCard; live: boolean }
  | { kind: "echo"; content: string };

/**
 * Visible lesson thread. A selected choice stays on its card.
 * The chip still sits above the first tutor line of the new step.
 */
export function lessonThreadEntries(
  messages: ThreadLine[],
  blocks: { index: number; type_label?: string; short_title?: string }[] | undefined,
  totalBlocks: number | undefined,
  held: HeldChoiceCard[],
  pending: string | null,
  live: { anchorId: string; prompt: string; choices: ChoiceOption[] } | null,
): LessonThreadEntry[] {
  const cards = choiceCardsForThread(messages, held);
  const entries: LessonThreadEntry[] = [];
  messages.forEach((message, index) => {
    const divider = lessonStepDivider(messages, index, blocks, totalBlocks);
    if (divider) entries.push({ kind: "chip", id: message.id, text: divider });
    if (!(message.role === "user" && isChoiceSelectionMessage(message.content))) {
      entries.push({ kind: "bubble", id: message.id });
    }
    for (const card of cards) {
      if (card.anchorId === message.id) entries.push({ kind: "choice", card, live: false });
    }
    if (live && live.anchorId === message.id && !cards.some((card) => card.anchorId === message.id)) {
      entries.push({
        kind: "choice",
        live: true,
        card: { anchorId: live.anchorId, prompt: live.prompt, choices: live.choices, selectedIds: [], note: "" },
      });
    }
  });
  if (pending && !suppressChoiceEcho(pending, messages, held)) {
    entries.push({ kind: "echo", content: pending });
  }
  return entries;
}
