export type KcNextStep = {
  kind: "coach" | "check";
  label: string;
  prompt: string;
  intent: string;
  item_id: string;
  depth: DepthLevel;
};

export type KcItemGoal = {
  id: string;
  text: string;
  priority: string;
  status: string;
  depth_shown?: string;
  depth_label?: string;
  depth_hints?: Partial<Record<DepthLevel, string>>;
  evidence: { kind: string; label?: string; state: string }[];
  child_view: string;
};

export type KcItemsPayload = {
  big_question: string;
  curiosity_prompts?: string[];
  show_me?: { label: string; text: string; intent: string; free_edit?: boolean }[];
  finish_depth?: string;
  active_goal_id?: string;
  pathway?: {
    all_core_met: boolean;
    next_stretch: string;
    active_goal_id: string;
    next_steps: KcNextStep[];
  };
  goals: KcItemGoal[];
  core_total: number;
  core_shown: number;
  evidence_total: number;
  evidence_done: number;
  open_check?: { id: string; question: string; options: string[]; item_ids: string[]; depth?: string };
  last_check?: {
    id: string;
    question?: string;
    options?: string[];
    item_ids?: string[];
    depth?: string;
    picked_index: number;
    correct: boolean;
    correct_index: number;
    counted: string;
    sureness?: string;
    answered_seq?: number;
  };
  buttons: { id: string; label: string; intent: string; item_id: string }[];
  signals: { key: string; label: string; value: number }[];
  strength_line: string;
  notes: { after_seq: number; text: string }[];
  ready_to_close: boolean;
  retry_goal_ids: string[];
  wonders?: { id: string; text: string; source: string; status: string }[];
  offered_wonder?: { text: string } | null;
  finished?: {
    verdict: string;
    goals: {
      id: string;
      text: string;
      status: string;
      level_shown: number;
      depth_shown?: string;
      depth_label?: string;
      child_view: string;
    }[];
    kept?: { kind: string; text: string; label?: string }[];
    course_summary?: string;
  };
};

export function ringFraction(shown: number, total: number): number {
  if (total <= 0) return 0;
  return Math.max(0, Math.min(1, shown / total));
}

export function progressRingFraction(items: {
  evidence_done?: number;
  evidence_total?: number;
  core_shown?: number;
  core_total?: number;
  goals?: { priority?: string; status?: string }[];
}): number {
  const evTotal = items.evidence_total ?? 0;
  if (evTotal > 0) {
    return ringFraction(items.evidence_done ?? 0, evTotal);
  }
  const coreGoals = (items.goals ?? []).filter((goal) => goal.priority !== "stretch");
  const shown = coreGoals.filter((goal) => goal.status === "shown" || goal.status === "shown_with_help").length;
  const total = items.core_total || coreGoals.length;
  return ringFraction(Math.max(items.core_shown ?? 0, shown), total);
}

export function basicShownCount(goals: { priority?: string; depth_shown?: string }[] | undefined): number {
  return (goals ?? []).filter((goal) => goal.priority !== "stretch" && depthRank(goal.depth_shown) > 0).length;
}

export function lessonProgressLine(items: {
  finish_depth?: string;
  core_shown?: number;
  core_total?: number;
  goals?: { priority?: string; status?: string; depth_shown?: string }[];
}): string {
  const coreGoals = (items.goals ?? []).filter((goal) => goal.priority !== "stretch");
  const total = items.core_total || coreGoals.length;
  const shownFromGoals = coreGoals.filter((goal) => goal.status === "shown" || goal.status === "shown_with_help").length;
  const coreShown = Math.max(items.core_shown ?? 0, shownFromGoals);
  const finish = finishDepthLabel(items.finish_depth);
  const basicShown = basicShownCount(items.goals);
  if (items.finish_depth && items.finish_depth !== "basic" && coreShown < total && basicShown > coreShown) {
    return `Basic on ${basicShown} of ${total} · ${coreShown} of ${total} at ${finish || "Deeper"}`;
  }
  if (finish) return `${coreShown} of ${total} at ${finish}`;
  return `${coreShown} of ${total} outcomes`;
}

export function finishDepthHint(
  goals: { priority?: string; depth_shown?: string }[],
  finishDepth: string | undefined,
  coreShown: number,
  coreTotal: number,
): string {
  if (!finishDepth || coreTotal <= 0 || coreShown >= coreTotal) return "";
  const waitingGoals = goals.filter(
    (goal) => goal.priority !== "stretch" && depthRank(goal.depth_shown) > 0 && !finishDepthMet(goal, finishDepth),
  );
  if (!waitingGoals.length) return "";
  const need = finishDepthLabel(finishDepth);
  const highest = Math.max(...waitingGoals.map((goal) => depthRank(goal.depth_shown)));
  if (highest >= 2) {
    return `Deeper is strong progress. This topic counts an outcome when it reaches ${need}.`;
  }
  return `Basic is a start. This topic counts an outcome when it reaches ${need}.`;
}

export function courseHeaderCounts(input: {
  courseStars?: number;
  progressStars?: number;
  courseDone?: number;
  progressDone?: number;
  courseTotal?: number;
  progressTotal?: number;
}): { stars: number; done: number; total: number } {
  return {
    stars: Math.max(input.courseStars ?? 0, input.progressStars ?? 0),
    done: Math.max(input.courseDone ?? 0, input.progressDone ?? 0),
    total: Math.max(input.courseTotal ?? 0, input.progressTotal ?? 0),
  };
}

export function answeredCheckCard(
  last: KcItemsPayload["last_check"] | undefined,
): NonNullable<KcItemsPayload["open_check"]> | null {
  if (!last?.question || !last.options?.length) return null;
  return {
    id: last.id,
    question: last.question,
    options: last.options,
    item_ids: last.item_ids ?? [],
    ...(last.depth ? { depth: last.depth } : {}),
  };
}

export function goalStateLabel(status: string): string {
  if (status === "shown") return "Got it";
  if (status === "shown_with_help") return "Got it with a hint";
  if (status === "working") return "Working on it";
  return "Not yet";
}

export function depthRank(depth: string | undefined): number {
  if (depth === "basic") return 1;
  if (depth === "deeper") return 2;
  if (depth === "expert") return 3;
  return 0;
}

export function depthReachedLabel(goal: { depth_shown?: string; depth_label?: string }): string {
  if (goal.depth_label) return goal.depth_label;
  if (goal.depth_shown === "basic") return "Basic";
  if (goal.depth_shown === "deeper") return "Deeper";
  if (goal.depth_shown === "expert") return "Expert";
  return "Not yet";
}

export function finishDepthLabel(depth: string | undefined): string {
  if (depth === "deeper") return "Deeper";
  if (depth === "expert") return "Expert";
  if (depth === "basic") return "Basic";
  return "";
}

export function finishDepthMet(
  goal: { depth_shown?: string },
  finishDepth: string | undefined,
): boolean {
  const need = depthRank(finishDepth);
  return need > 0 && depthRank(goal.depth_shown) >= need;
}

export function canGoDeeper(goal: { depth_shown?: string }, finishDepth?: string): boolean {
  void finishDepth;
  const shown = depthRank(goal.depth_shown);
  return shown >= 1 && shown < 3;
}

export function canStillGoDeeper(goal: { depth_shown?: string }): boolean {
  return depthRank(goal.depth_shown) < 3;
}

export const DEPTH_BLOCKS = ["Basic", "Deeper", "Expert"] as const;

export const DEPTH_LEVELS = [
  { word: "basic", label: "Basic", subtitle: "Big Picture" },
  { word: "deeper", label: "Deeper", subtitle: "Why & Use" },
  { word: "expert", label: "Expert", subtitle: "Limits & Teach" },
] as const;

export type DepthLevel = (typeof DEPTH_LEVELS)[number]["word"];

export function depthSubtitle(depth: string | undefined): string {
  const level = depthLevelWord(depth ?? "");
  if (!level) return "";
  return DEPTH_LEVELS.find((item) => item.word === level)?.subtitle ?? "";
}

export function depthBlocksReached(depth: string | undefined): number {
  return depthRank(depth);
}

export function depthLevelWord(label: string): DepthLevel | "" {
  const cleaned = label.trim().toLowerCase();
  if (cleaned === "basic" || cleaned === "deeper" || cleaned === "expert") return cleaned;
  return "";
}

export function reachLevelLine(levelLabel: string, outcome: string): string {
  const text = outcome.replace(/\s+/g, " ").trim();
  const level = depthLevelWord(levelLabel);
  if (level === "basic") return `Walk me through the big picture of ${text}`;
  if (level === "deeper") return `Help me understand why and how to use ${text}`;
  if (level === "expert") return `Challenge me on limits and edge cases for ${text}`;
  return `Help me reach ${levelLabel} on ${text}`;
}

export function checkLevelLine(levelLabel: string, outcome: string): string {
  const text = outcome.replace(/\s+/g, " ").trim();
  const level = depthLevelWord(levelLabel) || "basic";
  const label = finishDepthLabel(level) || "Basic";
  const article = level === "expert" ? "an" : "a";
  return `Test me with ${article} ${label} challenge on ${text}`;
}

export function depthHintText(goal: Pick<KcItemGoal, "depth_hints">, level: DepthLevel): string {
  const custom = goal.depth_hints?.[level]?.trim();
  if (custom) return custom;
  if (level === "basic") return "Name the main idea and key parts in your own words.";
  if (level === "deeper") return "Explain why it works and apply it to a new situation.";
  return "Spot when the simple rule breaks, catch a common mistake, or teach it clearly.";
}

export function effectiveActiveGoalId(
  items: Pick<KcItemsPayload, "goals" | "active_goal_id" | "pathway"> | undefined,
  selectedGoalId?: string | null,
): string {
  if (!items) return "";
  const trimmed = (selectedGoalId ?? "").trim();
  if (trimmed && items.goals.some((goal) => goal.id === trimmed)) {
    return trimmed;
  }
  return items.active_goal_id || items.pathway?.active_goal_id || "";
}

function nextStepsForGoal(
  goal: KcItemGoal,
  finishDepth: string | undefined,
  readyToClose: boolean | undefined,
): KcNextStep[] {
  const next = nextOpenDepthLevel(goal);
  if (!next) return [];
  const finishRank = depthRank(finishDepth) || 1;
  const isStretch = Boolean(
    readyToClose || goal.priority === "stretch" || depthRank(goal.depth_shown) >= finishRank,
  );
  const label = finishDepthLabel(next);
  const sub = depthSubtitle(next);
  const article = next === "expert" ? "an" : "a";
  const coachLabel = isStretch
    ? `Stretch to ${label}: ${sub}`
    : next === "basic"
      ? `Start ${label}: ${sub}`
      : `Level up to ${label}: ${sub}`;
  return [
    {
      kind: "coach",
      label: coachLabel,
      prompt: reachLevelLine(label, goal.text),
      intent: "deeper",
      item_id: goal.id,
      depth: next,
    },
    {
      kind: "check",
      label: `Try ${article} ${label} check`,
      prompt: checkLevelLine(label, goal.text),
      intent: "check",
      item_id: goal.id,
      depth: next,
    },
  ];
}

export function nextStepItems(
  items: KcItemsPayload | undefined,
  selectedGoalId?: string | null,
): KcNextStep[] {
  if (!items || items.open_check || items.finished) return [];
  const serverActiveId = items.active_goal_id || items.pathway?.active_goal_id || "";
  const chosenId = effectiveActiveGoalId(items, selectedGoalId);
  const overridden = Boolean(chosenId && chosenId !== serverActiveId);
  if (!overridden && Array.isArray(items.pathway?.next_steps)) {
    return items.pathway.next_steps.slice(0, 2);
  }
  if (overridden) {
    const selectedGoal = items.goals.find((goal) => goal.id === chosenId);
    if (selectedGoal) {
      return nextStepsForGoal(selectedGoal, items.finish_depth, items.ready_to_close);
    }
  }
  const core = items.goals.filter((goal) => goal.priority !== "stretch");
  const pool = core.length ? core : items.goals;
  if (!pool.length) return [];
  const finishRank = depthRank(items.finish_depth) || 1;
  const active =
    pool.find((goal) => goal.id === chosenId && depthRank(goal.depth_shown) < finishRank) ??
    pool.find((goal) => depthRank(goal.depth_shown) < finishRank) ??
    pool.find((goal) => depthRank(goal.depth_shown) < 3) ??
    items.goals.find((goal) => depthRank(goal.depth_shown) < 3);
  if (!active) return [];
  return nextStepsForGoal(active, items.finish_depth, items.ready_to_close);
}

export function levelIsShown(goal: { depth_shown?: string }, level: string): boolean {
  const need = depthRank(level);
  return need > 0 && depthRank(goal.depth_shown) >= need;
}

export function currentDepthLevel(goal: { depth_shown?: string }): DepthLevel | "" {
  const shown = depthRank(goal.depth_shown);
  if (shown < 1 || shown > 3) return "";
  return DEPTH_LEVELS[shown - 1].word;
}

export function nextOpenDepthLevel(goal: { depth_shown?: string }): DepthLevel | "" {
  const shown = depthRank(goal.depth_shown);
  if (shown >= 3) return "";
  return DEPTH_LEVELS[shown].word;
}

export function requestedDepthFromLine(text: string): DepthLevel | "" {
  const legacy = text.match(/\bhelp me reach (basic|deeper|expert)\b/i);
  if (legacy) return depthLevelWord(legacy[1]);
  const check = text.match(/\b(?:test me|quiz me|give me|try)\b.*\b(basic|deeper|expert)\b/i);
  if (check) return depthLevelWord(check[1]);
  if (/\b(?:limits and edge cases|challenge me on limits)\b/i.test(text)) return "expert";
  if (/\b(?:why and how to use|help me understand why)\b/i.test(text)) return "deeper";
  if (/\b(?:walk me through the )?big picture\b/i.test(text)) return "basic";
  return "";
}

export function shortOutcome(text: string): string {
  let cleaned = text.replace(/\s+/g, " ").trim().replace(/[.?!]+$/g, "");
  cleaned = cleaned.replace(/^(name|explain|predict|describe|identify|list|state)\s+/i, "");
  cleaned = cleaned.replace(/\s+in an example$/i, "");
  if (cleaned.length <= 42) return cleaned;
  const cut = cleaned.slice(0, 42);
  const broken = cut.replace(/\s+\S*$/, "").trim();
  return `${broken || cut}…`;
}

export function shortGoalLabel(
  goals: { id: string; text: string }[],
  goalId: string | undefined,
): string {
  const text = outcomeText(goals, goalId ? [goalId] : []);
  return text ? shortOutcome(text) : "";
}

const CURIOSITY_IMPERATIVE =
  /^(?:compare|contrast|use|apply|classify|analyze|analyse|evaluate|identify|describe|explain|predict|name|list|state|cite|support|demonstrate|show|trace|connect|distinguish|determine|interpret|examine|investigate|summarize|summarise|synthesize|argue|defend|critique|justify|relate|check|test|solve|calculate|measure|draw|sketch|map|label|define|recall|recognize|recognise|find|spot|notice|tell|give|write|create|build|choose|pick|match|sort)\s+/i;

const CURIOSITY_TASK_META =
  /^(?:a\s+different\s+detail\s+from|different\s+details\s+from|a\s+detail\s+from|details\s+from|evidence\s+from|an\s+example\s+from|examples\s+from|information\s+from|a\s+quote\s+from|the\s+events\s+told\s+in|the\s+details\s+of|the\s+roles\s+of|the\s+ideas\s+in)\s+/i;

const CURIOSITY_TRAILING_STOP =
  /(?:[\s,;:\-—]+|\b(?:and|or|but|the|a|an|of|in|on|to|for|with|from|by|at|as|that|which|who|such|like|about|into|between))+$/i;

const CURIOSITY_COMMON_LEAD =
  /^(The|A|An|This|That|These|Those|Each|Every|Both|Some|Many|Most|All|How|Why|What|When|Where|Whether|Ancient|Modern|Early|Later|Classical|Operant|Unconditioned|Conditioned|Extinction|Opportunity|Productive|Allocative|Repeated|Different|Common|Everyday|Daily|Major|Main|Key|Core|Basic|Simple|Real|Natural|Pairing|Learning|Thinking|Believing|Assuming|Confusing|Mixing)\b/;

const CURIOSITY_BAD_END =
  /(?:[,;:\-—…]|\b(?:and|or|but|the|a|an|of|in|on|to|for|with|from|by|at|as|that|which|such|like|about|into|between))\?$/i;

const CURIOSITY_LEAK =
  /\b(?:what should i know about|(?:about|behind|of)\s+(?:compare|use|apply|classify|identify|describe|explain|predict|name|list|cite|support|demonstrate)\b)/i;

const CURIOSITY_ANGLES = [
  (phrase: string) => `What's a surprising story or detail behind ${phrase}?`,
  (phrase: string) => `What do people often misunderstand about ${phrase}?`,
  (phrase: string) => `What's a real-life example that brings ${phrase} to life?`,
  (phrase: string) => `What's one hidden detail about ${phrase} that most people miss?`,
] as const;

function lowercaseCommonLead(phrase: string): string {
  return phrase.replace(CURIOSITY_COMMON_LEAD, (match) => match.toLowerCase());
}

function cleanCuriosityPhrase(raw: string, maxLen = 58): string {
  let text = raw.replace(/\s+/g, " ").trim().replace(/[.?!]+$/g, "");
  if (!text) return "";
  for (let pass = 0; pass < 3; pass += 1) {
    const prev = text;
    text = text.replace(CURIOSITY_IMPERATIVE, "").trim();
    text = text.replace(CURIOSITY_TASK_META, "").trim();
    if (text === prev) break;
  }
  text = text.replace(/\s+(?:in an example|in your own words|with an example|to support your answer)$/i, "").trim();
  if (text.length > maxLen) {
    const cut = text.slice(0, maxLen);
    const boundary = Math.max(cut.lastIndexOf(","), cut.lastIndexOf(";"), cut.lastIndexOf(" — "), cut.lastIndexOf(" - "));
    text = boundary >= 14 ? cut.slice(0, boundary).trim() : cut.replace(/\s+\S*$/, "").trim();
  }
  for (let pass = 0; pass < 4; pass += 1) {
    const next = text.replace(CURIOSITY_TRAILING_STOP, "").trim();
    if (next === text) break;
    text = next;
  }
  if (text.length < 4 || CURIOSITY_IMPERATIVE.test(`${text} `)) return "";
  return lowercaseCommonLead(text);
}

function asQuestion(text: string, maxLen = 112): string {
  let cleaned = text.replace(/\s+/g, " ").trim();
  if (!cleaned) return "";
  cleaned = cleaned.replace(/[,;:\-—]+\s*\??$/, "").trim();
  if (!cleaned) return "";
  const question = /[?]$/.test(cleaned) ? cleaned : `${cleaned.replace(/[.!]+$/, "")}?`;
  if (question.length < 12 || question.length > maxLen) return "";
  if (CURIOSITY_BAD_END.test(question) || CURIOSITY_LEAK.test(question)) return "";
  return question;
}

function questionFromOutcome(text: string, angleSlot: number): string {
  const cleaned = text.replace(/\s+/g, " ").trim().replace(/[.?!]+$/g, "");
  if (!cleaned) return "";
  if (/^name\s+/i.test(cleaned)) {
    const rest = cleanCuriosityPhrase(cleaned.replace(/^name\s+/i, ""));
    if (rest) {
      const plural =
        /\b(?:parts|ways|types|kinds|steps|causes|factors|gods|myths|events|rules|reasons|examples|features|elements|stages|four|three|two|five)\b/i.test(
          rest,
        ) || /s$/i.test(rest);
      return asQuestion(`What ${plural ? "are" : "is"} ${rest}`);
    }
  }
  if (/^explain\s+(?:how|why|what|when|where)\b/i.test(cleaned)) {
    return asQuestion(`Can you explain ${cleaned.replace(/^explain\s+/i, "").trim()}`);
  }
  if (/^predict\s+what\s+happens\b/i.test(cleaned)) {
    const rest = cleaned.replace(/^predict\s+/i, "").trim();
    return asQuestion(rest.charAt(0).toUpperCase() + rest.slice(1));
  }
  const compareMatch = cleaned.match(/^compare\s+(.+?)\s+(?:with|to)\s+(.+)$/i);
  if (compareMatch) {
    const left = cleanCuriosityPhrase(compareMatch[1], 46);
    const rightRaw = compareMatch[2].trim();
    if (left && /^(?:how|why|what)\b/i.test(rightRaw)) {
      const q = asQuestion(`How does ${left} connect to ${rightRaw}`);
      if (q) return q;
    }
    const right = cleanCuriosityPhrase(rightRaw, 42);
    if (left && right) {
      const q = asQuestion(`How do ${left} and ${right} compare`);
      if (q) return q;
    }
    if (left) return asQuestion(CURIOSITY_ANGLES[angleSlot % CURIOSITY_ANGLES.length](left));
  }
  const usePurpose = cleaned.match(/^use\s+.+?\s+to\s+(?:explain|show|describe|illustrate|support|demonstrate)\s+(.+)$/i);
  if (usePurpose) {
    const target = usePurpose[1].trim();
    if (/^(?:how|why|what)\b/i.test(target)) {
      const q = asQuestion(`Can you explain ${target}`);
      if (q) return q;
    }
    const phrase = cleanCuriosityPhrase(target);
    if (phrase) return asQuestion(CURIOSITY_ANGLES[angleSlot % CURIOSITY_ANGLES.length](phrase));
  }
  const suchAs = /^use\s+/i.test(cleaned) ? cleaned.match(/\bsuch\s+as\s+(.+)$/i) : null;
  if (suchAs) {
    const phrase = cleanCuriosityPhrase(suchAs[1]);
    if (phrase) return asQuestion(CURIOSITY_ANGLES[angleSlot % CURIOSITY_ANGLES.length](phrase));
  }
  const diffMatch = cleaned.match(/\bdifference\s+between\s+(.+?)\s+and\s+(.+)$/i);
  if (diffMatch) {
    const left = cleanCuriosityPhrase(diffMatch[1], 36);
    const right = cleanCuriosityPhrase(diffMatch[2], 36);
    if (left && right) {
      const q = asQuestion(`What's the real difference between ${left} and ${right}`);
      if (q) return q;
    }
  }
  const phrase = cleanCuriosityPhrase(cleaned);
  if (!phrase) return "";
  if (/^(?:how|why|what)\b/i.test(phrase)) {
    return asQuestion(`Can you explain ${phrase}`);
  }
  return asQuestion(CURIOSITY_ANGLES[angleSlot % CURIOSITY_ANGLES.length](phrase));
}

export function understandLines(bigQuestion: string, goals: { text: string }[]): string[] {
  const lines: string[] = [];
  const add = (value: string) => {
    const line = value.replace(/\s+/g, " ").trim();
    if (!line) return;
    if (lines.some((existing) => existing.toLowerCase() === line.toLowerCase())) return;
    lines.push(line);
  };
  const topic = bigQuestion.replace(/\s+/g, " ").trim().replace(/[?]+$/g, "");
  if (topic) add(`Explain this topic: ${topic}`);
  for (const goal of goals) {
    if (lines.length >= 3) break;
    const text = goal.text.replace(/\s+/g, " ").trim();
    add(/^explain\b/i.test(text) ? text : `Explain: ${text}`);
  }
  if (lines.length < 3) add("Walk me through this topic step by step");
  return lines.slice(0, 4);
}

export function quizFillLine(count: 1 | 3 | 5): string {
  return count === 1 ? "Quiz me with 1 question" : `Quiz me with ${count} questions`;
}

export function curiousQuestions(
  bigQuestion: string,
  goals: { text: string }[],
  tutorButtons: { intent: string; label: string }[] = [],
  curatedPrompts: string[] = [],
  topicTitle = "",
): string[] {
  const questions: string[] = [];
  const usedStems = new Set<string>();
  let angleSlot = 0;

  const add = (value: string): boolean => {
    const question = asQuestion(value);
    if (!question) return false;
    const folded = question.toLowerCase();
    if (questions.some((existing) => existing.toLowerCase() === folded)) return false;
    const stem = folded.split(/\s+/).slice(0, 3).join(" ");
    if (usedStems.has(stem)) return false;
    usedStems.add(stem);
    questions.push(question);
    return true;
  };

  for (const prompt of curatedPrompts) {
    if (questions.length >= 3) break;
    add(prompt);
  }
  if (bigQuestion.trim() && questions.length < 3) add(bigQuestion);
  for (const button of tutorButtons) {
    if (questions.length >= 3) break;
    if (button.intent === "wonder" && button.label.includes("?") && !isPlaceholderQuestion(button.label)) {
      add(button.label);
    }
  }
  for (const goal of goals) {
    if (questions.length >= 3) break;
    const q = questionFromOutcome(goal.text, angleSlot);
    if (q && add(q)) {
      angleSlot += 1;
    }
  }
  const cleanTitle = topicTitle.replace(/\s+/g, " ").trim();
  if (questions.length < 2 && cleanTitle) {
    add(`What's a surprising story or real-world detail about ${cleanTitle}`);
  }
  if (questions.length === 0) {
    add("What's a surprising story or real-world detail about this topic");
  }
  return questions.slice(0, 3);
}

export function decisionButtons(
  buttons: { id: string; label: string; intent: string; item_id: string }[],
): { id: string; label: string; intent: string; item_id: string }[] {
  return buttons.filter((button) =>
    ["save_wonder", "explore_wonder", "continue", "dispute", "retry"].includes(button.intent),
  );
}

export function moveOnTarget(
  goals: { id: string; priority?: string; depth_shown?: string }[],
  finishDepth: string | undefined,
  fromId: string,
): { id: string; text?: string } | null {
  const core = goals.filter((goal) => goal.priority !== "stretch");
  if (!core.length) return null;
  if (core.every((goal) => finishDepthMet(goal, finishDepth))) return null;
  const start = Math.max(
    0,
    core.findIndex((goal) => goal.id === fromId),
  );
  for (let step = 1; step <= core.length; step += 1) {
    const goal = core[(start + step) % core.length];
    if (goal.id !== fromId && !finishDepthMet(goal, finishDepth)) return goal;
  }
  return null;
}

export function componentDepthLabel(
  goals: { priority?: string; depth_shown?: string; depth_label?: string }[],
): string {
  const core = goals.filter((goal) => goal.priority !== "stretch");
  if (!core.length) return "Not yet";
  const lowest = Math.min(...core.map((goal) => depthRank(goal.depth_shown)));
  if (lowest === 1) return "Basic";
  if (lowest === 2) return "Deeper";
  if (lowest === 3) return "Expert";
  return "Not yet";
}

export function isPlaceholderQuestion(text: string): boolean {
  const cleaned = text.trim().replace(/\s+/g, " ");
  if (!cleaned) return true;
  const folded = cleaned.toLocaleLowerCase().replace(/[.!?…]+$/g, "");
  if (
    folded === "i have a question" ||
    folded === "i have a new question" ||
    folded === "i'm curious" ||
    folded === "im curious" ||
    folded === "i wonder" ||
    folded === "curious" ||
    folded === "question"
  ) {
    return true;
  }
  return folded.startsWith("i have a question") && !cleaned.includes("?") && folded.length < 28;
}

export function asksForQuestion(button: { intent: string; label: string }): boolean {
  return button.intent === "wonder" && isPlaceholderQuestion(button.label);
}

export function replySubtitle(
  button: { intent: string; item_id: string; label: string },
  goals: { id: string; text: string }[],
): string {
  if (button.intent === "deeper" || button.intent === "wonder") return "";
  return outcomeText(goals, button.item_id ? [button.item_id] : []);
}

export function howOutcomeWasMet(status: string): string {
  if (status === "shown") return "On your own";
  if (status === "shown_with_help") return "With a hint";
  if (status === "working") return "Working on it";
  return "Not yet";
}

export function intentTag(intent: string): string {
  if (intent === "check") return "quick quiz";
  if (intent === "example") return "worked example";
  if (intent === "deeper") return "dig deeper";
  if (intent === "again" || intent === "explain") return "explain";
  if (intent === "wonder") return "question";
  if (intent === "explore_wonder") return "explore";
  if (intent === "save_wonder") return "save";
  if (intent === "continue") return "back";
  if (intent === "stuck") return "hint";
  return "";
}

export function outcomeText(goals: { id: string; text: string }[], itemIds: string[] | undefined): string {
  const id = (itemIds ?? []).find(Boolean);
  if (!id) return "";
  return goals.find((goal) => goal.id === id)?.text ?? "";
}

export function wonderOfferOpen(buttons: { intent: string }[]): boolean {
  return buttons.some((button) => button.intent === "save_wonder" || button.intent === "explore_wonder");
}

export type ChatEntry =
  | { kind: "message"; seq: number; role: string; content: string; id: string; diagram?: unknown }
  | { kind: "note"; seq: number; text: string }
  | { kind: "check"; seq: number; id: string };

export function chatEntries(
  messages: { id: string; role: string; content: string; seq: number; diagram?: unknown }[],
  notes: { after_seq: number; text: string }[],
): ChatEntry[] {
  const entries: ChatEntry[] = messages.map((message) => ({
    kind: "message",
    seq: message.seq,
    role: message.role,
    content: message.content,
    id: message.id,
    diagram: message.diagram,
  }));
  for (const note of notes) {
    entries.push({ kind: "note", seq: note.after_seq, text: note.text });
  }
  return entries.sort((left, right) => {
    if (left.seq !== right.seq) return left.seq - right.seq;
    const order = { message: 0, note: 1, check: 2 };
    return order[left.kind] - order[right.kind];
  });
}

export function pendingChildEcho(
  messages: { role: string; content: string }[],
  pending: { text: string; priorMatches: number } | null,
): string | null {
  if (!pending) return null;
  const matches = messages.filter((message) => message.role === "user" && message.content === pending.text).length;
  return matches <= pending.priorMatches ? pending.text : null;
}

export function lessonThread(
  messages: { id: string; role: string; content: string; seq: number; diagram?: unknown }[],
  notes: { after_seq: number; text: string }[],
  lastCheck: KcItemsPayload["last_check"] | undefined,
  openCheck: KcItemsPayload["open_check"] | undefined,
  pending: string | null = null,
): ChatEntry[] {
  const entries = chatEntries(messages, notes);
  if (!openCheck && lastCheck?.question && lastCheck.options?.length) {
    const seq = lastCheck.answered_seq || messages.filter((message) => message.role === "user").at(-1)?.seq || 0;
    entries.push({ kind: "check", seq, id: lastCheck.id });
    entries.sort((left, right) => {
      if (left.seq !== right.seq) return left.seq - right.seq;
      const order = { message: 0, note: 1, check: 2 };
      return order[left.kind] - order[right.kind];
    });
  }
  if (pending) {
    const seq = (messages.at(-1)?.seq ?? 0) + 1;
    entries.push({ kind: "message", seq, role: "user", content: pending, id: "pending-line" });
  }
  return entries;
}
