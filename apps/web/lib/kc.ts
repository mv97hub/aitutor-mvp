import type { SkillEndCard } from "./graph2";
import type { KcItemsPayload } from "./kc-items";
import type { TesterNote } from "./tester-feedback";

export type KcType = "factual" | "procedural" | "conceptual" | "causal" | "synthesis";

export type KcBlockType =
  | "topic_goal"
  | "mcq"
  | "case_study"
  | "socratic"
  | "curiosity"
  | "worked_example"
  | "spot_the_flaw"
  | "teach_back"
  | "retrieval_check"
  | "explanation"
  | "passage_ela";

export type KcMasteryClaim = { id: string; statement: string; skills?: string[] };

export type KcMasterySpec = {
  archetype: string;
  claims: KcMasteryClaim[];
  target_level: number;
  skills: string[];
};

export type KcBlock = {
  id: string;
  type: KcBlockType;
  data: Record<string, unknown>;
  claim_ids?: string[];
};

export type KcBlockProgress = {
  id: string;
  index: number;
  type: string;
  type_label: string;
  title: string;
  short_title: string;
  status: "completed" | "active" | "upcoming";
  outcome?: string | null;
  attempts?: number;
};

export type KcMisconception = { wrong_move: string; broken_kc: string };

export type KcTopicPair = { topic: string; goal: string };

export type KcComponent = {
  id: string;
  code: string;
  title: string;
  description: string;
  outline: string;
  topics: KcTopicPair[];
  kc_type: KcType | null;
  target: boolean;
  core_truth: string;
  rubric: string[];
  misconceptions: KcMisconception[];
  prerequisite_codes: string[];
  encompasses_codes: string[];
  type_fields: Record<string, unknown>;
  mastery_spec?: KcMasterySpec;
  learning_spec?: Record<string, unknown>;
  video_links?: string[];
  blocks?: KcBlock[];
  marked_complete: boolean;
  missing: string[];
  history: string;
};

export type KcCourse = {
  id: string;
  code: string;
  title: string;
  description: string;
  audience: string;
  kind: "mastery" | "time_boxed" | "curiosity";
  minutes: number | null;
  ready: boolean;
  published_at?: string | null;
  intake: KcIntake;
  brief: string;
  history: string;
  lesson_format?: "items";
  steering_mode?: "free_chat_scored" | "tutor_proposes";
  outcomes?: { id: string; text: string }[];
  done_rule?: Record<string, unknown>;
  maps?: unknown[];
  map_outlines?: unknown[];
  pending_map_outline?: unknown;
  components: KcComponent[];
  patches: KcComponent[];
};

export type KcStructure = {
  groups: {
    title?: string;
    unit_index?: number | null;
    components: {
      id: string;
      code: string;
      title: string;
      description: string;
      blocks?: { type: string }[];
      missing: string[];
      marked_complete: boolean;
    }[];
  }[];
};

export type KcNetwork = {
  nodes: { id: string; code: string; title: string; kc_type: string | null; target: boolean; patch: boolean }[];
  edges: { from_code: string; to_code: string; kind: "prerequisite_of" | "encompasses" }[];
};

export type KcComponentDraft = {
  kind: "component";
  code: string;
  title: string;
  description?: string;
  outline?: string;
  topics?: KcTopicPair[];
  kc_type?: KcType | null;
  core_truth: string;
  rubric?: string[];
  misconceptions: KcMisconception[];
  prerequisite_codes: string[];
  encompasses_codes: string[];
  type_fields?: Record<string, unknown>;
  mastery_spec?: KcMasterySpec;
  blocks?: KcBlock[];
};

export type KcCourseDraft = {
  kind: "course";
  components: {
    code: string;
    title: string;
    description: string;
    prerequisite_codes: string[];
    standards?: string[];
    mastery_spec?: KcMasterySpec;
    extension?: boolean;
    unit?: string;
    position?: number;
  }[];
};

export type KcDepth = "intro" | "standard" | "deep" | "curriculum";
export type KcReadingLevel = "easier" | "age" | "stronger";
export type KcUse = "" | "enrichment" | "school_support" | "test_prep";

export type KcIntake = {
  reading_level: KcReadingLevel;
  depth: KcDepth;
  component_count: number | null;
  use: KcUse;
  align_syllabus?: boolean;
  subject?: string;
  standard: string;
  standard_grade: string;
  standard_name: string;
  standard_text: string;
  starting_point: string;
  must_cover: string;
  must_avoid: string;
  interests: string;
  misconceptions_seen: string;
  source_text: string;
  source_text_cut?: boolean;
  standard_text_cut?: boolean;
};

export type KcStatement = {
  code: string;
  text: string;
};

export type KcCoverageStatus = "missing" | "light" | "covered";

export type KcCoverage = {
  rows: {
    code: string;
    text: string;
    components: string[];
    status: KcCoverageStatus;
    once_without_review: boolean;
  }[];
  gaps: string[];
  light: string[];
  once_without_review: string[];
  extensions: string[];
};

export type KcBlueprintComponent = {
  code: string;
  title: string;
  summary: string;
  prerequisites: string[];
  standards?: string[];
  mastery_spec?: KcMasterySpec;
  extension?: boolean;
};

export type KcBlueprintUnit = {
  title: string;
  summary: string;
  components: KcBlueprintComponent[];
};

export type KcBlueprint = {
  outcomes: string[];
  units: KcBlueprintUnit[];
};

export type KcPipelineStage = "brief" | "blueprint" | "unit" | "review";

export type KcPipelineNext = { stage: KcPipelineStage; unit: number | null } | null;

export type KcReviewCheck = { name: string; result: "ok" | "fixed" | "issue"; note: string };

export type KcPipeline = {
  stage: "brief" | "questions" | "standards" | "blueprint" | "edit_blueprint" | "units" | "review" | "draft";
  next: KcPipelineNext;
  brief: string;
  questions: string[];
  answers: { question: string; answer: string }[];
  standards: KcStatement[];
  standards_source: string;
  coverage: KcCoverage | null;
  blueprint: KcBlueprint | null;
  approved: boolean;
  units_total: number;
  units_done: number;
  descriptions: Record<string, string>;
  review: {
    checks: KcReviewCheck[];
    revised: string[];
    added: string[];
    outcomes_changed: boolean;
  } | null;
  pushed: boolean;
  missing: string[];
  draft: KcCourseDraft | null;
};

export type KcWarmupChoice = { id: string; text: string };

export type KcWarmupItem = {
  kc_id: string;
  code: string;
  title: string;
  stability: number;
  retrieval_strength: number;
  days_since_practice: number | null;
  estimated_minutes: number;
  prompt: string;
  input_mode: "choice" | "open";
  choices: KcWarmupChoice[];
  source_block_type?: string;
};

export type KcWarmupSubmitResponse = {
  kc_id: string;
  code: string;
  title: string;
  passed: boolean;
  old_stability: number;
  new_stability: number;
  retrieval_strength: number | null;
  expected_summary: string;
  feedback: string;
};

export type KcPlacementProbe = {
  kc_id: string;
  code: string;
  title: string;
  probe_number: number;
  max_probes: number;
  prompt: string;
  input_mode: "choice" | "open";
  choices: KcWarmupChoice[];
  unsure_choice_id: string | null;
  unsure_label: string | null;
  source_block_type?: string;
};

export type KcPlacementSummary = {
  eligible: boolean;
  status: "not_started" | "in_progress" | "completed" | "skipped";
  min_components: number;
  component_count: number;
  max_probes: number;
  probes_used: number;
  surmised_count: number;
  starting_kc_id: string | null;
  active_probe: KcPlacementProbe | null;
};

export type KcPlacementStepResponse = {
  status: "in_progress" | "completed";
  probes_used: number;
  max_probes: number;
  last_passed?: boolean;
  step_feedback?: string;
  surmised_count?: number;
  surmised_kc_ids?: string[];
  starting_component?: { id: string; code: string; title: string } | null;
  probe: KcPlacementProbe | null;
  message?: string;
};

export type KcCard = {
  role: "fastest" | "patch" | "stretch";
  label: string;
  id: string;
  code: string;
  title: string;
  kc_type: string | null;
  reason: string;
};

export type KcProgressBlock = {
  id: string;
  type: string;
  type_label: string;
  status: "completed" | "active";
  outcome?: "passed" | "revealed";
  attempts?: number;
  rubric?: string;
};

export type KcBlockDetail = {
  index: number;
  block_id: string;
  block_type: string;
  label: string;
  prompt_preview: string;
  rubric_line: string;
  counts_toward_mastery: boolean;
  status: "passed" | "revealed" | "active" | "upcoming";
  outcome: "passed" | "revealed" | null;
  attempts: number;
  max_retries: number | null;
  passed_on_first_try: boolean;
  eliminated_choices: string[];
};

export type KcAccomplishmentItem = {
  component_id: string | number;
  component_code: string;
  component_title: string;
  kind: "strength" | "mastered" | "first_try_streak";
  summary: string;
  detail: string | null;
};

export type KcOpportunityItem = {
  component_id: string | number;
  component_code: string;
  component_title: string;
  kind: "weakness" | "revealed_block" | "misconception" | "fragile_prerequisite" | "in_progress";
  summary: string;
  detail: string | null;
};

export type KcPathStone = {
  id: string;
  kc_id: string | null;
  code: string;
  title: string;
  stone_type: "pre_exam" | "concept" | "synthesis" | "warmup" | "patch" | "post_exam";
  status: "completed" | "in_progress" | "not_started";
  child_status: string;
  crown_tier: "none" | "silver_guided" | "gold_independent";
  freshness_pct: number;
  needs_warmup: boolean;
  ring_segments: { done: number; total: number };
  prerequisite_titles: string[];
  reason?: string;
  stars: number;
};

export type KcUnitGuidebook = {
  core_ideas: { kc_id: string; title: string; summary: string }[];
  explanation_cards: { stage_title: string; title: string; explanation: string; analogy: string }[];
  worked_examples: { stage_title: string; problem_statement: string; steps: string[] }[];
  watch_out_for: string[];
};

export type KcPathUnit = {
  unit_index: number;
  unit_id: string;
  title: string;
  description: string;
  theme_palette: string;
  can_do_statements: string[];
  guidebook: KcUnitGuidebook;
  jump_here_eligible: boolean;
  completed_stones: number;
  total_stones: number;
  stones: KcPathStone[];
};

export type KcProgress = {
  course_id: string;
  title: string;
  description?: string;
  audience?: string;
  kind: string;
  minutes: number | null;
  course?: {
    id: string;
    code: string;
    title: string;
    description: string;
    audience: string;
    kind: string;
    minutes: number | null;
  };
  known: number;
  total: number;
  total_count?: number;
  completed_count?: number;
  known_count?: number;
  fragile_count?: number;
  in_progress_count?: number;
  not_started_count?: number;
  percent: number;
  completion_percent?: number;
  count_label: string;
  course_complete?: boolean;
  next_course?: { id: string; code: string; title: string } | null;
  prerequisite_codes?: string[];
  unlocked?: boolean;
  total_outcomes_count?: number;
  shown_outcomes_count?: number;
  depth_rungs_count?: number;
  total_blocks_count?: number;
  completed_blocks_count?: number;
  first_try_pass_count?: number;
  stars?: number;
  star_block?: number;
  star_first_try?: number;
  star_topic?: number;
  star_crown?: number;
  finished_topic_count?: number;
  crown_topic_count?: number;
  last_active_at?: string | null;
  accomplishments?: KcAccomplishmentItem[];
  opportunities?: KcOpportunityItem[];
  edges?: { from_code: string; to_code: string; kind: "prerequisite_of" | "encompasses" }[];
  units: {
    id: string;
    code: string;
    title: string;
    goals?: {
      id: string;
      text: string;
      priority: string;
      status?: string;
      depth_shown?: string;
      depth_label?: string;
    }[];
    finish_depth?: string;
    component_depth?: string;
    component_depth_label?: string;
    description?: string;
    outline?: string;
    core_truth?: string;
    kc_type: string | null;
    summary?: string;
    patch: boolean;
    status: "completed" | "in_progress" | "not_started";
    mastery?: "" | "known" | "fragile";
    child_status?: string;
    practice_bonus?: boolean;
    p_known?: number;
    stability?: number;
    retrieval_strength?: number | null;
    needs_warmup?: boolean;
    finished_blocks?: number;
    shown_outcomes?: number;
    completed_blocks?: number;
    total_outcomes?: number;
    total_blocks?: number;
    depth_rungs?: number;
    passed_blocks_count?: number;
    revealed_blocks_count?: number;
    first_try_blocks_count?: number;
    total_attempts?: number;
    started_at?: string | null;
    completed_at?: string | null;
    updated_at?: string | null;
    strengths?: string;
    what_was_strong?: string;
    weaknesses?: string;
    what_to_work_on?: string;
    close_text?: string;
    score_justification?: string;
    prerequisite_codes?: string[];
    dependent_codes?: string[];
    misconceptions?: KcMisconception[];
    student_misconceptions?: string[];
    blocks?: KcProgressBlock[];
    block_details?: KcBlockDetail[];
    rubric?: string[];
    result?: {
      status: "known" | "fragile";
      rubric_met: string[];
      justification: string;
      strong: string;
      work_on: string;
    } | null;
  }[];
  ring: { id: string; code: string; title: string; kc_type: string | null; status: "known" | "fragile" | "not_started" }[];
  cards: KcCard[];
  warmups?: KcWarmupItem[];
  placement?: KcPlacementSummary | null;
  path_units?: KcPathUnit[];
  learner_notes?: { id: string; kind: string; label?: string; text: string; last_reinforced?: string }[];
  course_summary?: string;
};

export type KcTutorCourse = {
  id: string;
  code: string;
  title: string;
  description: string;
  audience: string;
  kind: string;
  minutes: number | null;
  component_count?: number;
  completed_count?: number;
  known_count?: number;
  fragile_count?: number;
  in_progress_count?: number;
  not_started_count?: number;
  percent?: number;
  known_percent?: number;
  prerequisite_codes?: string[];
  unlocked?: boolean;
  total_outcomes_count?: number;
  shown_outcomes_count?: number;
  depth_rungs_count?: number;
  total_blocks_count?: number;
  completed_blocks_count?: number;
  first_try_pass_count?: number;
  stars?: number;
  star_block?: number;
  star_first_try?: number;
  star_topic?: number;
  star_crown?: number;
  finished_topic_count?: number;
  crown_topic_count?: number;
  course_complete?: boolean;
  started?: boolean;
  current_topic?: {
    id: string;
    code: string;
    title: string;
    status: string;
    child_status: string;
    shown_outcomes?: number;
    total_outcomes?: number;
    depth_rungs?: number;
    completed_blocks?: number;
    total_blocks?: number;
  } | null;
  tutor?: {
    id: string;
    name: string;
    description: string;
    avatar_preset: string;
    avatar_url?: string | null;
    is_default?: boolean;
    source?: "course" | "preferred" | "default";
  } | null;
  last_active_at?: string | null;
  accomplishments_preview?: KcAccomplishmentItem[];
  opportunities_preview?: KcOpportunityItem[];
  warmup_count?: number;
  placement_eligible?: boolean;
  placement_status?: "not_started" | "in_progress" | "completed" | "skipped";
  placement_max_probes?: number;
  made_by?: string;
  is_new?: boolean;
};

export type KcChatSummary = {
  id: string;
  student_id: string;
  student_display_name: string;
  course_id: string;
  course_code: string;
  course_title: string;
  kc_id: string;
  kc_code: string;
  kc_title: string;
  kc_type: string | null;
  recipe: string;
  step: number;
  step_label: string;
  status: string;
  score: number | null;
  created_at: string;
  updated_at: string;
  message_count: number;
  safety_event_count?: number;
  unreviewed_safety_count?: number;
  tutor_model?: string;
};

export type KcChatDetail = {
  id: string;
  status: string;
  recipe: string;
  step: number;
  step_label: string;
  score: number | null;
  attempts: number;
  created_at: string;
  updated_at: string;
  tutor_model?: string;
  student: { id: string; display_name: string; tutor_model?: string; child_profile?: { tutor_model?: string } };
  course: { id: string; code: string; title: string };
  component: { id: string; code: string; title: string; kc_type: string | null };
  messages: { id: string; role: "user" | "assistant"; content: string; seq: number; created_at: string; diagram?: unknown }[];
  map_outlines?: unknown[];
  tester_notes?: TesterNote[];
  prompts: {
    id: string;
    session_id: string;
    message_id: string | null;
    seq: number;
    system_prompt: string;
    messages: unknown[];
    model: string;
    rubric_met?: string[];
    misconception?: string | null;
    created_at: string;
  }[];
  token_usage?: KcTokenUsage;
};

export type KcTokenCounts = {
  input_tokens: number;
  output_tokens: number;
  cached_tokens: number;
  total_tokens: number;
};

export type KcTokenTurn = KcTokenCounts & {
  id: string;
  created_at: string;
  kind: "speak" | "answer" | string;
  model: string;
  message_id?: string | null;
};

export type KcTokenUsage = {
  total: KcTokenCounts;
  turns: KcTokenTurn[];
};

export type KcDebugVariable = {
  name: string;
  value: string;
  layer?: string;
};

export type KcTutorSession = {
  items?: KcItemsPayload;
  id: string;
  student_id?: string;
  tutor_model?: string;
  course_id: string;
  kc_id: string;
  code: string;
  title: string;
  kc_type: string | null;
  recipe: string;
  step: number;
  step_label: string;
  status: string;
  score: number | null;
  revision?: number;
  scoring_version?: number;
  verdict?: string | null;
  end_card?: SkillEndCard | null;
  graph2_judge_status?: string;
  graph2_judge_pending?: boolean;
  unit_complete?: boolean;
  actions?: string[] | null;
  needs_speech: boolean;
  choice: {
    prompt: string;
    choices: { id: string; text: string }[];
    type?: "single" | "multi" | "order" | "flaw";
    explain?: boolean;
  } | null;
  total_blocks?: number;
  completed_blocks?: number;
  completion_pct?: number;
  requirements_done?: number;
  requirements_total?: number;
  stage_completion_pct?: number;
  fast_tracked_count?: number;
  fast_tracked_block_titles?: string[];
  active_block_index?: number;
  active_block_type?: string;
  active_substep?: string;
  active_substep_label?: string;
  active_block_card?: Record<string, unknown> | null;
  block_progress?: KcBlockProgress[];
  reply?: string;
  passed?: boolean;
  tutor_profile_id?: string;
  session_overlay?: {
    child?: Record<string, string>;
    overarching?: Record<string, string>;
    blocks?: Record<string, Record<string, string | number>>;
  };
  tutor_name?: string;
  tutor_slug?: string;
  tutor_description?: string;
  avatar_preset?: string;
  avatar_url?: string | null;
  redirect: { id: string; code: string; title: string } | null;
  messages: { id: string; role: "user" | "assistant"; content: string; seq: number; step?: number; diagram?: unknown }[];
  map_outlines?: unknown[];
  video_links?: string[];
};

export const AUDIENCES = ["6-8", "9-11", "12-14", "15-17", "18+"] as const;
export const KINDS = [
  { id: "mastery", label: "Mastery" },
  { id: "time_boxed", label: "Time boxed" },
  { id: "curiosity", label: "Curiosity" },
] as const;
export const READING_LEVELS = [
  { id: "easier", label: "Easier than the age band" },
  { id: "age", label: "Matches the age band" },
  { id: "stronger", label: "A stronger reader" },
] as const;
export const DEPTHS = [
  { id: "intro", label: "Quick intro" },
  { id: "standard", label: "Standard" },
  { id: "deep", label: "Deep dive" },
  { id: "curriculum", label: "Match curriculum (1 component per topic)" },
] as const;
export const COURSE_USES = [
  { id: "", label: "Not set" },
  { id: "enrichment", label: "Enrichment" },
  { id: "school_support", label: "School support" },
  { id: "test_prep", label: "Test prep" },
] as const;
export type KcCreatorMessage = {
  id: string;
  role: "user" | "assistant";
  content: string;
  seq: number;
  draft: KcComponentDraft | null;
  applied: boolean;
};

export type KcCreatorThread = {
  node_id: string;
  mirror: string;
  messages: KcCreatorMessage[];
  draft: KcComponentDraft | null;
};

export const TYPE_LABELS: Record<string, string> = {
  factual: "Factual",
  procedural: "Procedural",
  conceptual: "Conceptual principle",
  causal: "Causal or historical",
  synthesis: "Synthesis",
  unset: "No type yet",
};
