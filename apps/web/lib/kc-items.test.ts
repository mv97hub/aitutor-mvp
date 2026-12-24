import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

import {
  DEPTH_LEVELS,
  answeredCheckCard,
  asksForQuestion,
  chatEntries,
  canGoDeeper,
  canStillGoDeeper,
  curiousQuestions,
  currentDepthLevel,
  decisionButtons,
  depthBlocksReached,
  levelIsShown,
  nextOpenDepthLevel,
  reachLevelLine,
  requestedDepthFromLine,
  moveOnTarget,
  componentDepthLabel,
  depthReachedLabel,
  quizFillLine,
  shortOutcome,
  understandLines,
  courseHeaderCounts,
  finishDepthHint,
  finishDepthLabel,
  finishDepthMet,
  goalStateLabel,
  isPlaceholderQuestion,
  lessonThread,
  pendingChildEcho,
  replySubtitle,
  ringFraction,
} from "./kc-items.ts";

const webRoot = join(dirname(fileURLToPath(import.meta.url)), "..");

test("goal helpers label states and place goal lines after their message", () => {
  assert.equal(ringFraction(1, 4), 0.25);
  assert.equal(
    finishDepthHint([{ priority: "core", depth_shown: "basic" }], "deeper", 0, 3),
    "Basic is a start. This topic counts an outcome when it reaches Deeper.",
  );
  assert.equal(finishDepthHint([{ priority: "core", depth_shown: "deeper" }], "deeper", 3, 3), "");
  assert.deepEqual(courseHeaderCounts({ courseStars: 0, progressStars: 45, courseDone: 0, progressDone: 1, courseTotal: 9, progressTotal: 9 }), {
    stars: 45,
    done: 1,
    total: 9,
  });
  assert.equal(ringFraction(0, 0), 0);
  assert.equal(goalStateLabel("shown"), "Got it");
  assert.equal(goalStateLabel("shown_with_help"), "Got it with a hint");
  assert.equal(goalStateLabel("working"), "Working on it");
  assert.equal(goalStateLabel("not_yet"), "Not yet");
  assert.equal(depthReachedLabel({}), "Not yet");
  assert.equal(depthReachedLabel({ depth_shown: "basic" }), "Basic");
  assert.equal(depthReachedLabel({ depth_shown: "deeper" }), "Deeper");
  assert.equal(depthReachedLabel({ depth_shown: "expert" }), "Expert");
  assert.equal(finishDepthLabel("basic"), "Basic");
  assert.equal(finishDepthMet({ depth_shown: "basic" }, "basic"), true);
  assert.equal(finishDepthMet({ depth_shown: "basic" }, "deeper"), false);
  assert.equal(canGoDeeper({ depth_shown: "basic" }, "deeper"), true);
  assert.equal(canGoDeeper({ depth_shown: "basic" }, "basic"), true);
  assert.equal(canGoDeeper({ depth_shown: "expert" }, "basic"), false);
  assert.equal(canGoDeeper({ depth_shown: "not_yet" }, "deeper"), false);
  const goals = [
    { id: "g1", priority: "core", depth_shown: "basic" },
    { id: "g2", priority: "core", depth_shown: "" },
    { id: "g3", priority: "core", depth_shown: "deeper" },
  ];
  assert.equal(moveOnTarget(goals, "deeper", "g1")?.id, "g2");
  assert.equal(moveOnTarget(goals, "deeper", "g3")?.id, "g1");
  assert.equal(moveOnTarget([{ id: "g1", priority: "core", depth_shown: "deeper" }], "deeper", "g1"), null);
  assert.equal(componentDepthLabel([{ priority: "core", depth_shown: "deeper" }, { priority: "core", depth_shown: "basic" }]), "Basic");
  assert.equal(componentDepthLabel([{ priority: "core" }, { priority: "stretch", depth_shown: "expert" }]), "Not yet");
  const entries = chatEntries(
    [
      { id: "a", role: "assistant", content: "Hello", seq: 1 },
      { id: "b", role: "user", content: "Hi", seq: 2 },
    ],
    [{ after_seq: 2, text: "Goal met: Name the parts." }],
  );
  assert.deepEqual(
    entries.map((entry) => (entry.kind === "note" ? entry.text : entry.content)),
    ["Hello", "Hi", "Goal met: Name the parts."],
  );
});

test("goals screens do not read the stored key or the steering mode", () => {
  const card = readFileSync(join(webRoot, "components/learn/items/QuickCheckCard.tsx"), "utf8");
  assert.equal(card.includes("key_index"), false);
  assert.equal(/open_check[\s\S]{0,80}correct_index/.test(card), false);
  const folder = join(webRoot, "components/learn/items");
  for (const name of readdirSync(folder)) {
    const text = readFileSync(join(folder, name), "utf8");
    assert.equal(text.includes("steering_mode"), false, name);
  }
});

test("a new quick check starts with no pick", () => {
  const card = readFileSync(join(webRoot, "components/learn/items/QuickCheckCard.tsx"), "utf8");
  const lesson = readFileSync(join(webRoot, "components/learn/items/ItemLesson.tsx"), "utf8");
  assert.match(card, /useEffect\(\(\) => \{\s*setPicked\(null\);\s*\}, \[check\.id\]\)/);
  assert.match(lesson, /<QuickCheckCard\s+key=\{items\.open_check\.id\}/);
  assert.match(card, /if \(choice\) onAnswer\(picked, item\.id, choice\)/);
});

test("an answered quick check stays on the card with the pick and the mark", () => {
  const last = {
    id: "chk_1",
    question: "What starts evaporation?",
    options: ["The sun", "The wind", "The moon"],
    picked_index: 0,
    correct: true,
    correct_index: 0,
    counted: "yes",
  };
  assert.deepEqual(answeredCheckCard(last), {
    id: "chk_1",
    question: "What starts evaporation?",
    options: ["The sun", "The wind", "The moon"],
    item_ids: [],
  });
  assert.deepEqual(
    answeredCheckCard({ ...last, item_ids: ["g1"] })?.item_ids,
    ["g1"],
  );
  assert.equal(answeredCheckCard({ id: "chk_1", picked_index: 0, correct: true, correct_index: 0, counted: "yes" }), null);
  const lesson = readFileSync(join(webRoot, "components/learn/items/ItemLesson.tsx"), "utf8");
  const card = readFileSync(join(webRoot, "components/learn/items/QuickCheckCard.tsx"), "utf8");
  assert.match(lesson, /answeredCheckCard\(items\?\.last_check\)/);
  assert.match(lesson, /lessonThread\(/);
  assert.match(card, /answered\.correct \? "Right\." : "Wrong\."/);
  assert.match(card, /How sure are you\?/);
  assert.match(card, /Skip this check/);
  assert.match(card, /Asked before marking/);
  assert.match(card, /Quick check/);
  assert.match(card, /aria-pressed=\{chosen === index\}/);
});

test("the progress ring fills from the goals-met fraction", () => {
  const css = readFileSync(join(webRoot, "app/globals.css"), "utf8");
  const card = readFileSync(join(webRoot, "components/learn/items/ProgressCard.tsx"), "utf8");
  assert.match(card, /--il-ring/);
  assert.match(css, /\.il-ring \{[\s\S]*conic-gradient\([\s\S]*var\(--il-ring/);
});

test("learner lesson settings, phone goals, and the course creator stay usable", () => {
  const tutor = readFileSync(join(webRoot, "components/KcTutor.tsx"), "utf8");
  const editor = readFileSync(join(webRoot, "components/KcGoalsEditor.tsx"), "utf8");
  const css = readFileSync(join(webRoot, "app/globals.css"), "utf8");
  const settingsAt = tutor.lastIndexOf("<TutorSettingsDialog");
  const learnRail = tutor.indexOf('id="learn-session-sheet"');
  assert.ok(settingsAt > learnRail);
  assert.match(tutor, /Tutor settings/);
  assert.match(tutor, /learnStagePath\("\/learn"/);
  assert.match(tutor, /<GoalsSessionRail/);
  assert.match(readFileSync(join(webRoot, "components/learn/items/GoalsSessionRail.tsx"), "utf8"), /settingsOnly/);
  const saveAt = tutor.indexOf("async function saveSettings");
  const saveFn = tutor.slice(saveAt, tutor.indexOf("const components", saveAt));
  assert.match(saveFn, /if \(learnMode && studentId && courseId\)/);
  assert.match(saveFn, /learnStagePath/);
  assert.equal(saveFn.includes("tutorPath") && saveFn.indexOf("learnMode") < saveFn.indexOf("tutorPath"), true);
  assert.match(tutor, /<GoalsStrip items=\{session\.items\} \/>/);
  assert.match(tutor, /Topic Goals and progress/);
  assert.match(css, /\.il-learn-phone-goals \{ display: none; \}/);
  assert.match(css, /\.ds-shell\.kc-screen\.studio-shell \{[\s\S]*grid-template-rows: auto auto minmax\(0, 1fr\);/);
  assert.match(editor, /This course is ready\./);
  assert.match(editor, /router\.refresh\(\)/);
  assert.match(editor, /Finish depth/);
  assert.match(editor, /Basic/);
  assert.match(editor, /Deeper/);
  assert.match(editor, /Expert/);
  assert.match(editor, /Key items/);
  assert.match(editor, /Grading line/);
  assert.doesNotMatch(editor, /Recall/);
  assert.doesNotMatch(editor, /Key items, one per line/);
  assert.doesNotMatch(editor, /Course outcomes/);
  assert.doesNotMatch(editor, /Fixed check/);
  assert.doesNotMatch(editor, /Child text/);
  assert.doesNotMatch(editor, /Statement/);
});


test("the child screen shows topic goals and composer suggestions", () => {
  const panel = readFileSync(join(webRoot, "components/learn/items/GoalsPanel.tsx"), "utf8");
  const lesson = readFileSync(join(webRoot, "components/learn/items/ItemLesson.tsx"), "utf8");
  const finish = readFileSync(join(webRoot, "components/learn/items/TopicComplete.tsx"), "utf8");
  const pills = readFileSync(join(webRoot, "components/learn/items/ComposerPills.tsx"), "utf8");
  const parent = readFileSync(join(webRoot, "components/KcCourseProgress.tsx"), "utf8");
  const css = readFileSync(join(webRoot, "app/globals.css"), "utf8");
  assert.match(panel, /Topic Goals/);
  assert.doesNotMatch(panel, /Key success/);
  assert.match(panel, /il-goals-banner/);
  assert.match(panel, /il-goal-card/);
  assert.match(panel, /il-goal-num/);
  assert.match(panel, /Tap a level that is not done yet/);
  assert.doesNotMatch(panel, /Learning goals/);
  assert.doesNotMatch(panel, /key_items/);
  assert.doesNotMatch(lesson, /ReplyButtons/);
  assert.doesNotMatch(lesson, /What next\? Pick one, or just type\./);
  assert.match(lesson, /<ComposerPills/);
  assert.match(lesson, /<QuickCheckCard/);
  assert.match(lesson, /node\.scrollTop = node\.scrollHeight/);
  assert.match(lesson, /ref=\{lessonRef\}/);
  assert.match(lesson, /goals=\{items\.goals\}/);
  assert.match(lesson, /What's your question\?/);
  assert.match(lesson, /The tutor is thinking/);
  assert.match(lesson, /event\.key === "Enter" && !event\.shiftKey/);
  assert.match(pills, /I'm curious/);
  assert.match(pills, /Quiz me/);
  assert.match(pills, /Get deeper/);
  assert.match(pills, /Help/);
  assert.match(pills, />\s*Explain/);
  assert.doesNotMatch(pills, /Help me understand/);
  assert.match(pills, /▾/);
  assert.match(pills, /il-menu-caret/);
  assert.match(pills, /Tell me a fun fact about this/);
  assert.match(pills, /I'll type my own question/);
  assert.match(pills, /Say it another way/);
  assert.match(pills, /1 question/);
  assert.match(pills, /\$\{count\} questions/);
  assert.match(pills, /QUIZ_COUNTS = \[1, 3, 5\]/);
  assert.match(pills, /goal\.text/);
  assert.match(pills, /createPortal/);
  assert.doesNotMatch(pills, /scrollIntoView/);
  assert.match(css, /\.il-composer-menu \{[\s\S]*position: fixed;/);
  assert.match(css, /\.il-composer-menu \{[\s\S]*z-index: 70;/);
  assert.match(panel, /il-depth-bar/);
  assert.match(panel, /DEPTH_LEVELS/);
  assert.match(finish, /howOutcomeWasMet/);
  assert.match(finish, /depthReachedLabel/);
  assert.match(parent, /aria-label="Key success"/);
  assert.match(parent, /Got it with a hint/);
  assert.match(parent, /depthReachedLabel/);
  assert.match(parent, /Component depth/);
  assert.match(parent, /className="progress-goals"/);
  assert.match(css, /\.progress-goals li \{ display: grid;/);
  assert.match(panel, /depthReachedLabel/);
  assert.match(panel, /Finish depth/);
  assert.doesNotMatch(panel, /Get deeper/);
  assert.match(panel, /is-current/);
  assert.match(panel, /is-ready/);
  assert.match(panel, /is complete/);
  assert.match(panel, /Help me reach|reachLevelLine|onReachLevel/);
  assert.match(lesson, /reachLevelLine/);
  assert.match(lesson, /requestedDepthFromLine/);
  assert.match(lesson, /Help me reach|reachLevelLine/);
  assert.doesNotMatch(lesson, /I want to get deeper on:/);
  assert.doesNotMatch(panel, /Move on/);
  assert.match(panel, /Finish depth met/);
  assert.equal(shortOutcome("Name the four parts of classical conditioning in an example."), "the four parts of classical conditioning");
  assert.equal(quizFillLine(1), "Quiz me with 1 question");
  assert.equal(quizFillLine(3), "Quiz me with 3 questions");
  assert.equal(quizFillLine(5), "Quiz me with 5 questions");
  assert.deepEqual(
    understandLines("How can a sound make a dog's mouth water?", [
      { text: "Name the four parts of classical conditioning in an example." },
      { text: "Explain how a signal that meant nothing comes to cause a response." },
    ]),
    [
      "Explain this topic: How can a sound make a dog's mouth water",
      "Explain: Name the four parts of classical conditioning in an example.",
      "Explain how a signal that meant nothing comes to cause a response.",
    ],
  );
  assert.equal(depthBlocksReached("basic"), 1);
  assert.equal(depthBlocksReached("deeper"), 2);
  assert.equal(depthBlocksReached("expert"), 3);
  assert.equal(canStillGoDeeper({ depth_shown: "expert" }), false);
  assert.equal(
    reachLevelLine("Basic", "Name the four parts of classical conditioning in an example."),
    "Walk me through the big picture of Name the four parts of classical conditioning in an example.",
  );
  assert.equal(
    reachLevelLine("Deeper", "Name the four parts of classical conditioning in an example."),
    "Help me understand why and how to use Name the four parts of classical conditioning in an example.",
  );
  assert.equal(
    reachLevelLine("Expert", "Name the four parts of classical conditioning in an example."),
    "Challenge me on limits and edge cases for Name the four parts of classical conditioning in an example.",
  );
  assert.equal(levelIsShown({ depth_shown: "basic" }, "basic"), true);
  assert.equal(levelIsShown({ depth_shown: "basic" }, "deeper"), false);
  assert.equal(currentDepthLevel({ depth_shown: "deeper" }), "deeper");
  assert.equal(currentDepthLevel({}), "");
  assert.equal(nextOpenDepthLevel({}), "basic");
  assert.equal(nextOpenDepthLevel({ depth_shown: "basic" }), "deeper");
  assert.equal(nextOpenDepthLevel({ depth_shown: "deeper" }), "expert");
  assert.equal(nextOpenDepthLevel({ depth_shown: "expert" }), "");
  assert.equal(requestedDepthFromLine("Help me reach Expert on pairing"), "expert");
  assert.equal(requestedDepthFromLine("Walk me through the big picture of pairing"), "basic");
  assert.equal(requestedDepthFromLine("Help me understand why and how to use pairing"), "deeper");
  assert.equal(requestedDepthFromLine("Challenge me on limits and edge cases for pairing"), "expert");
  assert.deepEqual(
    curiousQuestions("How can a sound make a dog's mouth water?", [
      { text: "Name the four parts of classical conditioning in an example." },
      { text: "Explain how a signal that meant nothing comes to cause a response." },
    ]),
    [
      "How can a sound make a dog's mouth water?",
      "What are the four parts of classical conditioning?",
      "Can you explain how a signal that meant nothing comes to cause a response?",
    ],
  );
  assert.deepEqual(
    decisionButtons([
      { id: "b1", label: "Quiz me", intent: "check", item_id: "g1" },
      { id: "save-wonder", label: "Save it to my Wonder Jar", intent: "save_wonder", item_id: "" },
    ]).map((button) => button.intent),
    ["save_wonder"],
  );
  assert.doesNotMatch(panel, /Medium/);
  assert.doesNotMatch(panel, /Advanced/);
  const strip = readFileSync(join(webRoot, "components/learn/items/GoalsStrip.tsx"), "utf8");
  const mobile = readFileSync(join(webRoot, "components/learn/LearnMobileTutor.tsx"), "utf8");
  const tutor = readFileSync(join(webRoot, "components/KcTutor.tsx"), "utf8");
  assert.match(mobile, /onReachLevel/);
  assert.match(tutor, /onReachLevel/);
  assert.doesNotMatch(mobile, /onGoDeeper/);
  assert.doesNotMatch(tutor, /onGoDeeper/);
  assert.doesNotMatch(mobile, /onMoveOn/);
  assert.doesNotMatch(tutor, /onMoveOn/);
  assert.match(strip, /depthReachedLabel/);
  assert.match(strip, /Topic Goals/);
  assert.match(mobile, /learn-mobile-key-success-sheet/);
  assert.match(mobile, /Topic Goals and progress/);
  assert.match(mobile, /Topic Goals/);
  assert.match(mobile, /Settings/);
  assert.match(mobile, /learn-mobile-settings-sheet/);
  assert.doesNotMatch(mobile, /GoalsStrip/);
  assert.doesNotMatch(mobile, /learn-mobile-key-success"/);
  assert.doesNotMatch(mobile, /Key success/);
  assert.match(mobile, /<GoalsSessionRail/);
  assert.match(mobile, /onReachLevel/);
  const goalsRail = readFileSync(join(webRoot, "components/learn/items/GoalsSessionRail.tsx"), "utf8");
  assert.match(goalsRail, /<SessionPanels/);
  assert.match(goalsRail, /settingsOnly/);
  assert.match(goalsRail, /defaultOpen/);
  const panels = readFileSync(join(webRoot, "components/learn/SessionPanels.tsx"), "utf8");
  assert.match(panels, /How deep/);
  assert.match(panels, /item_walk/);
  assert.match(panels, /settingsOnly/);
  assert.match(tutor, /learn-session-close/);
  assert.match(css, /\.learn-session-rail \.il-panel \{ position: static;/);
  assert.match(css, /learn-course\.is-session \.learn-session-rail \{[\s\S]*position: fixed;/);
});

test("question and dig-deeper cards do not reuse the outcome sentence", () => {
  assert.equal(isPlaceholderQuestion("I have a question"), true);
  assert.equal(isPlaceholderQuestion("Why did the German states want to unite?"), false);
  assert.equal(asksForQuestion({ intent: "wonder", label: "I have a question" }), true);
  assert.equal(asksForQuestion({ intent: "wonder", label: "I'm curious" }), true);
  assert.equal(
    replySubtitle({ intent: "deeper", item_id: "g1", label: "How does rain form?" }, [{ id: "g1", text: "Explain evaporation." }]),
    "",
  );
  assert.equal(
    replySubtitle({ intent: "check", item_id: "g1", label: "Quiz me" }, [{ id: "g1", text: "Explain evaporation." }]),
    "Explain evaporation.",
  );
});

test("a marked check sits in thread order before the tutor follow-up", () => {
  const entries = lessonThread(
    [
      { id: "a", role: "assistant", content: "Here is a quick check.", seq: 1 },
      { id: "b", role: "user", content: "The conditioned stimulus", seq: 2 },
      { id: "c", role: "assistant", content: "Right. Now explain it in your own words.", seq: 3 },
    ],
    [],
    {
      id: "chk_1",
      question: "After training, what is the bell?",
      options: ["The conditioned stimulus", "Food", "The bell ringer"],
      picked_index: 0,
      correct: true,
      correct_index: 0,
      counted: "yes",
      answered_seq: 2,
    },
    undefined,
  );
  assert.deepEqual(
    entries.map((entry) => (entry.kind === "message" ? entry.content : entry.kind)),
    ["Here is a quick check.", "The conditioned stimulus", "check", "Right. Now explain it in your own words."],
  );
});

test("a sent line stays in the thread until the stored child message arrives", () => {
  const opening = [{ id: "a", role: "assistant", content: "What is evaporation?", seq: 1 }];
  const waiting = lessonThread(opening, [], undefined, undefined, "Water turns into vapor.");
  assert.deepEqual(
    waiting.map((entry) => (entry.kind === "message" ? `${entry.role}:${entry.content}` : entry.kind)),
    ["assistant:What is evaporation?", "user:Water turns into vapor."],
  );
  assert.equal(waiting.at(-1)?.kind === "message" && waiting.at(-1).id, "pending-line");
  assert.equal(pendingChildEcho(opening, { text: "Water turns into vapor.", priorMatches: 0 }), "Water turns into vapor.");
  const stored = [
    ...opening,
    { id: "b", role: "user", content: "Water turns into vapor.", seq: 2 },
  ];
  assert.equal(pendingChildEcho(stored, { text: "Water turns into vapor.", priorMatches: 0 }), null);
  const echoed = lessonThread(stored, [], undefined, undefined, pendingChildEcho(stored, { text: "Water turns into vapor.", priorMatches: 0 }));
  assert.equal(echoed.filter((entry) => entry.kind === "message" && entry.role === "user").length, 1);
  const lesson = readFileSync(join(webRoot, "components/learn/items/ItemLesson.tsx"), "utf8");
  assert.match(lesson, /setPendingLine\(\{ text: cleaned, priorMatches \}\)/);
  assert.match(lesson, /setDraft\(""\)/);
  assert.match(lesson, /pendingChildEcho\(live\.messages, pendingLine\)/);
  const send = lesson.slice(lesson.indexOf("async function send"), lesson.indexOf("function fillComposer"));
  assert.ok(send.indexOf('setDraft("")') < send.indexOf("fetch("));
  assert.ok(send.lastIndexOf('setDraft("")') < send.indexOf("fetch("));
  assert.match(lesson, /sendingRef\.current/);
  assert.match(lesson, /if \(!cleaned \|\| busy \|\| sendingRef\.current\) return;/);
  const composer = lesson.slice(lesson.indexOf('className="il-composer"'));
  assert.ok(lesson.lastIndexOf('role="alert"') < lesson.indexOf('className="il-composer"'));
  assert.match(composer, /disabled=\{busy \|\| !draft\.trim\(\)\}/);
});

test("a stored lesson diagram stays on the tutor message", () => {
  const diagram = { kind: "boxes", layout: "row", labels: ["Bell", "Food"] };
  const entries = lessonThread(
    [{ id: "a", role: "assistant", content: "The bell, then the food.", seq: 1, diagram }],
    [],
    undefined,
    undefined,
  );
  assert.equal(entries[0]?.kind, "message");
  if (entries[0]?.kind === "message") assert.deepEqual(entries[0].diagram, diagram);
});

test("goals lesson scrolls inside the clipped lesson shell", () => {
  const css = readFileSync(join(webRoot, "app/globals.css"), "utf8");
  const rule = css.match(/\.ds-stage > \.il-lesson,\s*\.learn-mobile-chat > \.il-lesson \{[^}]+\}/)?.[0] ?? "";
  assert.match(rule, /flex:\s*1 1 0%/);
  assert.match(rule, /min-height:\s*0/);
  assert.match(rule, /overflow-y:\s*auto/);
  assert.match(rule, /-webkit-overflow-scrolling:\s*touch/);
  const tutor = readFileSync(join(webRoot, "components/KcTutor.tsx"), "utf8");
  const mobile = readFileSync(join(webRoot, "components/learn/LearnMobileTutor.tsx"), "utf8");
  const lesson = readFileSync(join(webRoot, "components/learn/items/ItemLesson.tsx"), "utf8");
  assert.match(tutor, /<ItemLesson/);
  assert.match(mobile, /<ItemLesson/);
  assert.match(lesson, /node\.scrollTop = node\.scrollHeight/);
});

test("depth pills carry plain subtitles, course length is labeled, 18+ is available, and speak forwards item_walk user_message", () => {
  assert.deepEqual(
    DEPTH_LEVELS.map((row) => [row.word, row.label, row.subtitle]),
    [
      ["basic", "Basic", "Big Picture"],
      ["deeper", "Deeper", "Why & Use"],
      ["expert", "Expert", "Limits & Teach"],
    ],
  );
  assert.match(finishDepthHint([{ priority: "core", depth_shown: "basic" }], "deeper", 0, 1), /Deeper/);
  assert.match(finishDepthHint([{ priority: "core", depth_shown: "deeper" }], "expert", 0, 1), /Expert/);
  const intake = readFileSync(join(webRoot, "components/KcIntakeForm.tsx"), "utf8");
  const parentBuilder = readFileSync(join(webRoot, "components/parent/builder/ParentBuilder.tsx"), "utf8");
  const describeChat = readFileSync(join(webRoot, "components/parent/builder/DescribeChat.tsx"), "utf8");
  assert.match(intake, /Course length/);
  assert.match(parentBuilder, /Course length/);
  assert.match(describeChat, /course length/i);
  const kcLib = readFileSync(join(webRoot, "lib/kc.ts"), "utf8");
  const parentLib = readFileSync(join(webRoot, "lib/parent.ts"), "utf8");
  const parentLibrary = readFileSync(join(webRoot, "lib/parent-library.ts"), "utf8");
  assert.match(kcLib, /"18\+"/);
  assert.match(parentLib, /"18\+"/);
  assert.match(parentLibrary, /"18\+"/);
  const speakRoute = readFileSync(join(webRoot, "app/api/kc/tutor/speak/route.ts"), "utf8");
  assert.match(speakRoute, /prior\.recipe === "item_walk"/);
  assert.match(speakRoute, /bundle\.user_message/);
});
