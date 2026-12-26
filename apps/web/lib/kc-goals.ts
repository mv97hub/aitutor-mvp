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

export type KcFinishDepth = "basic" | "deeper" | "expert";

export type KcLearningGoal = {
  id: string;
  text: string;
  kind: "fact" | "concept" | "procedure" | "cause" | "judgement";
  target_level: KcDepth;
  priority: "core" | "stretch";
  success: { line: string; checks: string[] };
  skills: string[];
  misconceptions: KcGoalMisconception[];
  basic: string;
  deeper: string;
  expert: string;
};

export type KcKeyItem = {
  text: string;
  basic: string;
  deeper: string;
  expert: string;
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
  finish_depth: KcFinishDepth;
  outcomes: KcLearningGoal[];
  key_items: KcKeyItem[];
  material: unknown[];
  map_ids?: string[];
  fixed_check?: KcFixedCheck;
};

export const DEPTH_WORDS: { level: KcDepth; label: string }[] = [
  { level: 1, label: "Recall" },
  { level: 2, label: "Explain" },
  { level: 3, label: "Use" },
];

export const FINISH_DEPTH_WORDS: { value: KcFinishDepth; label: string }[] = [
  { value: "basic", label: "Basic" },
  { value: "deeper", label: "Deeper" },
  { value: "expert", label: "Expert" },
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

export function finishDepthFromAudience(audience: unknown): KcFinishDepth {
  const text = String(audience || "")
    .trim()
    .toLowerCase();
  if (!text) return "basic";
  if (["university", "college", "undergrad"].some((word) => text.includes(word))) return "expert";
  if (text.includes("adult")) return "deeper";
  const match = /(\d+)/.exec(text);
  if (match) {
    const age = Number(match[1]);
    if (age >= 12) return "deeper";
    return "basic";
  }
  return "basic";
}

export function finishDepth(value: unknown, audience?: unknown): KcFinishDepth {
  const word = String(value || "")
    .trim()
    .toLowerCase();
  if (word === "basic" || word === "deeper" || word === "expert") return word;
  return finishDepthFromAudience(audience);
}

export function emptyKeyItem(): KcKeyItem {
  return { text: "", basic: "", deeper: "", expert: "" };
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
    basic: "",
    deeper: "",
    expert: "",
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

export function emptySpec(audience?: unknown): KcLearningSpec {
  return {
    version: 2,
    big_question: "",
    hooks: [],
    finish_depth: finishDepthFromAudience(audience),
    outcomes: [],
    key_items: [],
    material: [],
    map_ids: [],
  };
}

function asKeyItem(raw: unknown): KcKeyItem {
  if (raw && typeof raw === "object") {
    const body = raw as Record<string, unknown>;
    return {
      text: String(body.text || ""),
      basic: String(body.basic || ""),
      deeper: String(body.deeper || ""),
      expert: String(body.expert || ""),
    };
  }
  return { text: String(raw || ""), basic: "", deeper: "", expert: "" };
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
  const line = String(success.line || "");
  return {
    id: String(body.id || `g${index + 1}`),
    text: sentence,
    kind: (["fact", "concept", "procedure", "cause", "judgement"].includes(kind) ? kind : "concept") as KcLearningGoal["kind"],
    target_level: depthLevel(body.depth ?? body.target_level),
    priority: body.priority === "stretch" ? "stretch" : "core",
    success: { line, checks: checks.length ? checks : [""] },
    skills: Array.isArray(body.skills) ? body.skills.map(String) : [],
    misconceptions,
    basic: String(body.basic || line),
    deeper: String(body.deeper || ""),
    expert: String(body.expert || ""),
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
export function specFromComponent(raw: unknown, audience?: unknown): KcLearningSpec {
  if (!raw || typeof raw !== "object") return emptySpec(audience);
  const body = raw as Record<string, unknown>;
  const rows = Array.isArray(body.outcomes) ? body.outcomes : Array.isArray(body.items) ? body.items : [];
  const spec: KcLearningSpec = {
    version: 2,
    big_question: String(body.big_question || ""),
    hooks: Array.isArray(body.hooks) ? body.hooks.map(String).filter(Boolean) : [],
    finish_depth: finishDepth(body.finish_depth, audience),
    outcomes: rows.map(asGoal),
    key_items: Array.isArray(body.key_items) ? body.key_items.map(asKeyItem) : [],
    material: Array.isArray(body.material) ? body.material : [],
    map_ids: Array.isArray(body.map_ids) ? body.map_ids.map(String).filter(Boolean) : [],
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
    finish_depth: spec.finish_depth,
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
      basic: goal.basic,
      deeper: goal.deeper,
      expert: goal.expert,
    })),
    key_items: spec.key_items
      .map((item) => ({
        text: item.text.trim(),
        basic: item.basic.trim(),
        deeper: item.deeper.trim(),
        expert: item.expert.trim(),
      }))
      .filter((item) => item.text),
    material: spec.material,
    map_ids: spec.map_ids ?? [],
  };
  if (spec.fixed_check) payload.fixed_check = spec.fixed_check;
  return payload;
}
