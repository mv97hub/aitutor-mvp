import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

import { chatEntries, goalStateLabel, ringFraction } from "./kc-items.ts";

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
