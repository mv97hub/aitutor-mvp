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

export type KcLearningGoal = {
  id: string;
  statement: string;
  child_text: string;
  kind: "fact" | "concept" | "procedure" | "cause" | "judgement";
  target_level: 1 | 2 | 3;
  priority: "core" | "stretch";
  success: { line: string; checks: string[] };
  skills: string[];
  misconceptions: KcGoalMisconception[];
  outcome_ids: string[];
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
  items: KcLearningGoal[];
  material: unknown[];
  fixed_check: KcFixedCheck;
};

export function emptyGoal(id: string): KcLearningGoal {
  return {
    id,
    statement: "",
    child_text: "",
    kind: "concept",
    target_level: 2,
    priority: "core",
    success: { line: "", checks: [""] },
    skills: [],
    misconceptions: [],
    outcome_ids: [],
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
    version: 1,
    big_question: "",
    hooks: [""],
    items: [],
    material: [],
    fixed_check: { question: "", options: ["", "", ""], answer_index: 0, item_id: "" },
  };
}
