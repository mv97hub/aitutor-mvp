import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

import { answeredCheckCard, chatEntries, goalStateLabel, ringFraction } from "./kc-items.ts";

const webRoot = join(dirname(fileURLToPath(import.meta.url)), "..");

test("goal helpers label states and place goal lines after their message", () => {
  assert.equal(ringFraction(1, 4), 0.25);
  assert.equal(ringFraction(0, 0), 0);
  assert.equal(goalStateLabel("shown"), "Got it");
  assert.equal(goalStateLabel("shown_with_help"), "Got it with a hint");
  assert.equal(goalStateLabel("working"), "Working on it");
  assert.equal(goalStateLabel("not_yet"), "Not yet");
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
  assert.match(card, /answered\.correct \? "Right\." : "Wrong\."/);
  assert.match(card, /How sure are you\?/);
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
  assert.match(tutor, /<GoalsStrip items=\{session\.items\} \/>/);
  assert.match(tutor, /Key success and progress/);
  assert.match(css, /\.il-learn-phone-goals \{ display: none; \}/);
  assert.match(css, /\.ds-shell\.kc-screen\.studio-shell \{[\s\S]*grid-template-rows: auto auto minmax\(0, 1fr\);/);
  assert.match(editor, /This course is ready\./);
  assert.match(editor, /router\.refresh\(\)/);
  assert.match(editor, /Key items, one per line/);
  assert.match(editor, /Grading line/);
  assert.doesNotMatch(editor, /Course outcomes/);
  assert.doesNotMatch(editor, /Fixed check/);
  assert.doesNotMatch(editor, /Child text/);
  assert.doesNotMatch(editor, /Statement/);
});


test("the child screen shows key success, reply buttons, and the wonder offer", () => {
  const panel = readFileSync(join(webRoot, "components/learn/items/GoalsPanel.tsx"), "utf8");
  const replies = readFileSync(join(webRoot, "components/learn/items/ReplyButtons.tsx"), "utf8");
  const lesson = readFileSync(join(webRoot, "components/learn/items/ItemLesson.tsx"), "utf8");
  const finish = readFileSync(join(webRoot, "components/learn/items/TopicComplete.tsx"), "utf8");
  const always = readFileSync(join(webRoot, "components/learn/items/AlwaysRow.tsx"), "utf8");
  const parent = readFileSync(join(webRoot, "components/KcCourseProgress.tsx"), "utf8");
  const css = readFileSync(join(webRoot, "app/globals.css"), "utf8");
  assert.match(panel, /Key success/);
  assert.doesNotMatch(panel, /Learning goals/);
  assert.doesNotMatch(panel, /key_items/);
  assert.match(replies, /What next\? Pick one, or just type\./);
  assert.match(replies, /il-reply-outcome/);
  assert.match(lesson, /<ReplyButtons/);
  assert.match(lesson, /goals=\{items\.goals\}/);
  assert.match(always, /Quiz me/);
  assert.match(always, /I wonder/);
  assert.match(finish, /howOutcomeWasMet/);
  assert.match(parent, /aria-label="Key success"/);
  assert.match(parent, /Got it with a hint/);
  assert.match(parent, /className="progress-goals"/);
  assert.match(css, /\.progress-goals li \{ display: grid;/);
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
  assert.match(tutor, /<ItemLesson/);
  assert.match(mobile, /<ItemLesson/);
});
