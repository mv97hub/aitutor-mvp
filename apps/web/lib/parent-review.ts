/** Plain words for the five lesson types, the six course checks, and a child's read-only look. */

export const LESSON_TYPES = [
  { id: "procedural_conceptual", label: "How-to skill" },
  { id: "causal_systems", label: "How something works" },
  { id: "textual_interpretive", label: "Reading a text" },
  { id: "factual_terminological", label: "Facts and words" },
  { id: "normative_synthesis", label: "Weighing ideas" },
] as const;

export type LessonTypeId = (typeof LESSON_TYPES)[number]["id"];

export const ACTIVITY_CAP = 8;

export const ACTIVITY_NAMES: Record<string, string> = {
  curiosity: "Curiosity hook",
  explanation: "Explanation",
  worked_example: "Worked example",
  spot_the_flaw: "Spot the flaw",
  mcq: "Multiple choice",
  case_study: "Case study",
  teach_back: "Teach-back",
  socratic: "Socratic discussion",
  retrieval_check: "Retrieval check",
  passage_ela: "Reading passage",
  topic_goal: "Topic and goal",
};

const CHECK_NAMES: Record<string, string> = {
  gaps: "Missing ideas",
  overlap: "Repeated ideas",
  jumps: "A jump that is too big",
  capstone: "A finishing lesson",
  outcomes: "What the child will be able to do",
  reading_level: "Reading level",
};

const CHECK_ORDER = ["gaps", "overlap", "jumps", "capstone", "outcomes", "reading_level"] as const;

const RESULT_WORDS: Record<string, string> = {
  ok: "Looks good",
  fixed: "Fixed",
  issue: "Needs a look",
};

export type ReviewCheck = { name: string; result: string; note: string };

export function lessonTypeName(id: string): string {
  return LESSON_TYPES.find((item) => item.id === id)?.label ?? "";
}

export function activityName(type: string): string {
  return ACTIVITY_NAMES[type] ?? "Activity";
}

export function reviewChecks(checks: ReviewCheck[] | null | undefined): { name: string; sentence: string }[] {
  return CHECK_ORDER.map((name) => {
    const found = (checks ?? []).find((item) => item.name === name);
    const title = CHECK_NAMES[name] ?? name;
    if (!found) return { name, sentence: `${title}: Not checked yet.` };
    const result = RESULT_WORDS[found.result] ?? "Needs a look";
    const note = found.note.trim();
    return { name, sentence: note ? `${title}: ${result}. ${note}` : `${title}: ${result}.` };
  });
}

export function moveItem<T>(items: T[], index: number, direction: -1 | 1): T[] {
  const target = index + direction;
  if (target < 0 || target >= items.length) return items;
  const next = items.slice();
  const [item] = next.splice(index, 1);
  next.splice(target, 0, item as T);
  return next;
}

type Data = Record<string, unknown>;

function text(value: unknown): string {
  return typeof value === "string" ? value.trim() : "";
}

function topicsOf(data: Data): { title: string; explanation: string }[] {
  if (!Array.isArray(data.topics)) return [];
  return data.topics
    .filter((item): item is Data => Boolean(item) && typeof item === "object")
    .map((item) => ({ title: text(item.title), explanation: text(item.explanation) }));
}

function choicesOf(data: Data): string[] {
  if (!Array.isArray(data.choices)) return [];
  return data.choices
    .filter((item): item is Data => Boolean(item) && typeof item === "object")
    .map((item) => text(item.text))
    .filter(Boolean);
}

function stepsOf(data: Data): string[] {
  if (!Array.isArray(data.steps)) return [];
  return data.steps
    .map((item) => (item && typeof item === "object" ? text((item as Data).step_text) : text(item)))
    .filter(Boolean);
}

/** The words a child meets, without the answer key. */
export function childLines(type: string, data: Data): string[] {
  const lines: string[] = [];
  const add = (...values: unknown[]) => {
    for (const value of values) {
      const line = text(value);
      if (line) lines.push(line);
    }
  };
  if (type === "curiosity") add(data.phenomenon_hook, data.prediction_question, data.bridge_to_unit);
  else if (type === "explanation") {
    add(data.block_title);
    for (const topic of topicsOf(data)) add(topic.title, topic.explanation);
    add(data.summary_takeaway);
  } else if (type === "mcq") {
    add(data.question_stem, ...choicesOf(data));
  } else if (type === "case_study") add(data.case_a, data.case_b, data.prediction_prompt);
  else if (type === "socratic") {
    add(data.central_dilemma, data.initial_probe);
    if (Array.isArray(data.counterexamples)) add(...data.counterexamples);
  } else if (type === "worked_example") add(data.problem_statement, ...stepsOf(data), data.solo_problem);
  else if (type === "spot_the_flaw") add(data.rookie_work);
  else if (type === "teach_back") add(data.peer_persona_prompt, data.peer_follow_up_question);
  else if (type === "retrieval_check") add(data.recall_prompt);
  else if (type === "passage_ela") {
    add(data.passage_title, data.passage_text, data.central_idea_question, data.evidence_prompt, data.analysis_question);
  } else if (type === "topic_goal") add(data.topic, data.goal);
  return lines;
}

const PRIMARY: Record<string, string> = {
  curiosity: "phenomenon_hook",
  mcq: "question_stem",
  case_study: "case_a",
  socratic: "central_dilemma",
  worked_example: "problem_statement",
  spot_the_flaw: "rookie_work",
  teach_back: "peer_persona_prompt",
  retrieval_check: "recall_prompt",
  passage_ela: "passage_text",
  topic_goal: "goal",
};

export function activityText(type: string, data: Data): string {
  if (type === "explanation") {
    const topic = topicsOf(data)[0];
    return topic?.explanation || text(data.summary_takeaway) || text(data.block_title);
  }
  const key = PRIMARY[type];
  return key ? text(data[key]) : "";
}

export function withActivityText(type: string, data: Data, value: string): Data {
  if (type === "explanation") {
    const topics = topicsOf(data);
    const first = topics[0] ?? { title: "The idea", explanation: "" };
    return { ...data, topics: [{ ...first, explanation: value }, ...topics.slice(1)] };
  }
  const key = PRIMARY[type];
  if (!key) return data;
  return { ...data, [key]: value };
}

export function blankActivity(type: string, id: string): { id: string; type: string; data: Data } {
  return { id, type, data: withActivityText(type, {}, "New activity.") };
}
