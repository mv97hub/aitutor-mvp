
export type ConfigField =
  | { key: string; label: string; help: string; kind: "enum"; options: readonly (readonly [string, string])[] }
  | { key: string; label: string; help: string; kind: "int"; min: number; max: number }
  | { key: string; label: string; help: string; kind: "bool" };

export type KcTutorConfig = {
  overarching: Record<string, string | number>;
};

const ENUM = (
  key: string,
  label: string,
  help: string,
  options: readonly (readonly [string, string])[],
): ConfigField => ({ key, label, help, kind: "enum", options });

const INT = (key: string, label: string, help: string, min: number, max: number): ConfigField => ({
  key,
  label,
  help,
  kind: "int",
  min,
  max,
});

const BOOL = (key: string, label: string, help: string): ConfigField => ({ key, label, help, kind: "bool" });

export const OVERARCHING_FIELDS: ConfigField[] = [
  ENUM("orient_framing", "Orient framing", "How the component outline is introduced before the first block.", [
    ["none", "None"],
    ["brief_hook", "Brief hook"],
    ["elaborate_outline", "Elaborate outline"],
  ]),
  ENUM(
    "instructional_stance",
    "Instructional stance",
    "Default teaching philosophy when introducing a block concept.",
    [
      ["direct_instruction_first", "Direct instruction first (Model the rule concisely before asking)"],
      ["guided_discovery", "Guided discovery (Short concrete anchor + guiding question)"],
      ["productive_challenge_first", "Productive challenge first (Let learner try first, teach from attempt)"],
    ],
  ),
  ENUM(
    "scaffolding_escalation",
    "Scaffolding escalation",
    "Contingent hint progression when a learner misses a step.",
    [
      ["socratic_probing", "Socratic probing (Targeted diagnostic questions to spot the gap)"],
      ["progressive_nudge_then_scaffold", "Progressive nudge, then scaffold (Brief nudge first, breakdown next)"],
      ["worked_example_on_first_miss", "Worked example on first miss (Parallel worked step right away)"],
    ],
  ),
  ENUM("stay_on_course", "Stay on course", "What the tutor does when the learner leaves the component.", [
    ["strict", "Strict"],
    ["brief_answer_then_return", "Brief answer, then return"],
    ["exploratory", "Exploratory"],
  ]),
  ENUM("misconception_policy", "Misconception policy", "How a named misconception is handled.", [
    ["nudge_without_naming", "Nudge without naming (Guide away with a contrasting question)"],
    ["explain_and_retry_once", "Explain and retry once"],
    ["immediate_redirect", "Immediate redirect"],
  ]),
  ENUM(
    "prerequisite_support_policy",
    "Prerequisite support policy",
    "How fragile or missing prerequisites in Layer 1 are supported.",
    [
      ["inline_micro_recap", "Inline micro-recap (1-sentence reminder of fragile prerequisite when relevant)"],
      ["scaffold_heavily", "Scaffold heavily (Proactively break down steps depending on fragile prerequisites)"],
      ["no_special_adjustment", "No special adjustment (Treat prerequisites normally unless asked)"],
    ],
  ),
  ENUM(
    "encouragement_style",
    "Encouragement style",
    "Process praise names the reasoning move. Matter-of-fact confirms warmly. Minimal stays quiet.",
    [
      ["process_praise", "Process praise"],
      ["matter_of_fact_confirm", "Matter-of-fact confirm"],
      ["minimal", "Minimal"],
    ],
  ),
  ENUM("close_summary_depth", "Close summary depth", "How the tutor closes a finished component.", [
    ["concise", "Concise"],
    ["restate_in_learner_words", "Restate in the learner's words"],
    ["diagnostic_strengths_and_gaps", "Diagnostic strengths and gaps"],
  ]),
  INT("explanation_depth", "Explanation depth", "How long and layered an explanation is, from a short overview to a deep dive.", 1, 5),
  ENUM("check_in_prompt_style", "Check-in", "How the tutor asks before finishing an explanation.", [
    ["questions_or_elaborate", "Any questions?"],
    ["curiosity_invitation", "What do you wonder?"],
    ["brief_ready_check", "Ready to go on?"],
  ]),
];

function defaults(): KcTutorConfig {
  return {
    overarching: {
      orient_framing: "elaborate_outline",
      instructional_stance: "guided_discovery",
      scaffolding_escalation: "progressive_nudge_then_scaffold",
      stay_on_course: "brief_answer_then_return",
      misconception_policy: "explain_and_retry_once",
      prerequisite_support_policy: "inline_micro_recap",
      encouragement_style: "process_praise",
      close_summary_depth: "diagnostic_strengths_and_gaps",
      explanation_depth: 4,
      check_in_prompt_style: "questions_or_elaborate",
    },
  };
}

export const DEFAULT_KC_TUTOR_CONFIG: KcTutorConfig = defaults();

function accepts(field: ConfigField, value: unknown): value is string | number | boolean {
  if (field.kind === "bool") return typeof value === "boolean";
  if (field.kind === "int") return typeof value === "number" && Number.isInteger(value) && value >= field.min && value <= field.max;
  return typeof value === "string" && field.options.some(([id]) => id === value);
}

/** Fill any missing or invalid tutor-config value from the academic defaults. */
export function kcTutorConfigFrom(raw: unknown): KcTutorConfig {
  const next = defaults();
  if (!raw || typeof raw !== "object") return next;
  const source = raw as { overarching?: Record<string, unknown> };
  const over = source.overarching;
  if (over && typeof over === "object") {
    for (const field of OVERARCHING_FIELDS) {
      let incoming = over[field.key];
      if (field.key === "encouragement_style" && incoming === "brief_confirm") {
        incoming = "matter_of_fact_confirm";
      } else if (field.key === "close_summary_depth" && incoming === "elaborate_strengths_and_weaknesses") {
        incoming = "diagnostic_strengths_and_gaps";
      } else if (field.key === "misconception_policy" && incoming === "retry_once") {
        incoming = "explain_and_retry_once";
      }
      if (accepts(field, incoming)) next.overarching[field.key] = incoming as string | number;
    }
  }
  return next;
}
