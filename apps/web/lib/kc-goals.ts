export type KcOutcome = { id: string; text: string };

export const OUTCOME_MIN = 3;
export const OUTCOME_MAX = 6;

export function canRemoveOutcome(count: number): boolean {
  return count > OUTCOME_MIN;
}

export function canAddOutcome(count: number): boolean {
  return count < OUTCOME_MAX;
}

export type KcGoalMisconception = { id: string; text: string };

export type KcDepth = 1 | 2 | 3;

export type KcLearningGoal = {
  id: string;
  text: string;
  kind: "fact" | "concept" | "procedure" | "cause" | "judgement";
  target_level: KcDepth;
  priority: "core" | "stretch";
  success: { line: string; checks: string[] };
  skills: string[];
  misconceptions: KcGoalMisconception[];
};

export type KcFixedCheck = {
  question: string;
  options: string[];
  answer_index: number;
  item_id: string;
};

export type KcLearningSpec = {
  version: number;
  big_question: string;
  hooks: string[];
  outcomes: KcLearningGoal[];
  key_items: string[];
  material: unknown[];
  fixed_check?: KcFixedCheck;
};

export const DEPTH_WORDS: { level: KcDepth; label: string }[] = [
  { level: 1, label: "Recall" },
  { level: 2, label: "Explain" },
  { level: 3, label: "Use" },
];

export function depthLevel(value: unknown): KcDepth {
  if (value === 1 || value === 2 || value === 3) return value;
  const word = String(value || "")
    .trim()
    .toLowerCase();
  if (word === "recall") return 1;
  if (word === "use") return 3;
  return 2;
}

export function emptyGoal(id: string): KcLearningGoal {
  return {
    id,
    text: "",
    kind: "concept",
    target_level: 2,
    priority: "core",
    success: { line: "", checks: [""] },
    skills: [],
    misconceptions: [],
  };
}

export function nextGoalId(items: { id: string }[]): string {
  let highest = 0;
  for (const item of items) {
    const match = /^g(\d+)$/.exec(item.id);
    if (match) highest = Math.max(highest, Number(match[1]));
  }
  return `g${highest + 1}`;
}

export function moveItem<T>(items: T[], index: number, direction: -1 | 1): T[] {
  const next = index + direction;
  if (index < 0 || next < 0 || index >= items.length || next >= items.length) return items;
  const copy = items.slice();
  const [row] = copy.splice(index, 1);
  copy.splice(next, 0, row);
  return copy;
}

export function emptySpec(): KcLearningSpec {
  return {
    version: 2,
    big_question: "",
    hooks: [],
    outcomes: [],
    key_items: [],
    material: [],
  };
}

function asGoal(raw: unknown, index: number): KcLearningGoal {
  const body = raw && typeof raw === "object" ? (raw as Record<string, unknown>) : {};
  const success = body.success && typeof body.success === "object" ? (body.success as Record<string, unknown>) : {};
  const checks = Array.isArray(success.checks) ? success.checks.map(String) : [""];
  const misconceptions = Array.isArray(body.misconceptions)
    ? body.misconceptions
        .filter((item): item is Record<string, unknown> => Boolean(item) && typeof item === "object")
        .map((item, misconceptionIndex) => ({
          id: String(item.id || `m${misconceptionIndex + 1}`),
          text: String(item.text || ""),
        }))
    : [];
  const sentence = String(body.text || body.child_text || body.statement || "");
  const kind = String(body.kind || "concept");
  return {
    id: String(body.id || `g${index + 1}`),
    text: sentence,
    kind: (["fact", "concept", "procedure", "cause", "judgement"].includes(kind) ? kind : "concept") as KcLearningGoal["kind"],
    target_level: depthLevel(body.depth ?? body.target_level),
    priority: body.priority === "stretch" ? "stretch" : "core",
    success: { line: String(success.line || ""), checks: checks.length ? checks : [""] },
    skills: Array.isArray(body.skills) ? body.skills.map(String) : [],
    misconceptions,
  };
}

function storedCheck(raw: unknown): KcFixedCheck | undefined {
  if (!raw || typeof raw !== "object") return undefined;
  const check = raw as Record<string, unknown>;
  const question = String(check.question || "").trim();
  const options = Array.isArray(check.options) ? check.options.map(String) : [];
  if (!question && !options.some((item) => item.trim())) return undefined;
  return {
    question,
    options,
    answer_index: Number(check.answer_index) || 0,
    item_id: String(check.item_id || ""),
  };
}

/** Read a version 1 or version 2 lesson spec into the editor shape. */
export function specFromComponent(raw: unknown): KcLearningSpec {
  if (!raw || typeof raw !== "object") return emptySpec();
  const body = raw as Record<string, unknown>;
  const rows = Array.isArray(body.outcomes) ? body.outcomes : Array.isArray(body.items) ? body.items : [];
  const spec: KcLearningSpec = {
    version: 2,
    big_question: String(body.big_question || ""),
    hooks: Array.isArray(body.hooks) ? body.hooks.map(String).filter(Boolean) : [],
    outcomes: rows.map(asGoal),
    key_items: Array.isArray(body.key_items)
      ? body.key_items.map((item) => (item && typeof item === "object" ? String((item as { text?: unknown }).text || "") : String(item)))
      : [],
    material: Array.isArray(body.material) ? body.material : [],
  };
  const check = storedCheck(body.fixed_check);
  if (check) spec.fixed_check = check;
  return spec;
}

/** Version 2 payload the learning-spec save accepts. A stored fixed check is kept, not edited. */
export function specForSave(spec: KcLearningSpec): Record<string, unknown> {
  const payload: Record<string, unknown> = {
    version: 2,
    big_question: spec.big_question,
    hooks: spec.hooks.map((item) => item.trim()).filter(Boolean).slice(0, 2),
    outcomes: spec.outcomes.map((goal) => ({
      id: goal.id,
      text: goal.text,
      kind: goal.kind,
      target_level: goal.target_level,
      priority: goal.priority,
      success: {
        line: goal.success.line,
        checks: goal.success.checks.map((item) => item.trim()).filter(Boolean),
      },
      skills: goal.skills,
      misconceptions: goal.misconceptions.filter((item) => item.text.trim()),
    })),
    key_items: spec.key_items.map((item) => item.trim()).filter(Boolean),
    material: spec.material,
  };
  if (spec.fixed_check) payload.fixed_check = spec.fixed_check;
  return payload;
}
