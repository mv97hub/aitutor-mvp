import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

import type { KcItemsPayload } from "./kc-items.ts";
import {
  chatProgressSummary,
  keySuccessSummary,
  tutorSummary,
  wonderJarSummary,
} from "./panel-summaries.ts";

const webRoot = join(dirname(fileURLToPath(import.meta.url)), "..");

function items(partial: Partial<KcItemsPayload> = {}): KcItemsPayload {
  return {
    big_question: "How can a sound make a dog's mouth water?",
    finish_depth: "deeper",
    goals: [
      {
        id: "g1",
        text: "Name the four parts of classical conditioning in an example.",
        priority: "core",
        status: "shown",
        depth_shown: "deeper",
        evidence: [],
        child_view: "",
      },
    ],
    core_total: 3,
    core_shown: 1,
    evidence_total: 0,
    evidence_done: 0,
    buttons: [],
    signals: [],
    strength_line: "",
    notes: [],
    ready_to_close: false,
    retry_goal_ids: [],
    wonders: [],
    ...partial,
  };
}

test("closed accordion rows keep a one-line summary", () => {
  assert.equal(keySuccessSummary(items()), "1 of 3 at Deeper");
  assert.equal(wonderJarSummary(items()), "No saved questions yet");
  assert.equal(
    wonderJarSummary(items({ wonders: [{ id: "w1", text: "Why does the bell work?", source: "child", status: "saved" }] })),
    "1 saved question",
  );
  assert.equal(
    wonderJarSummary(
      items({
        wonders: [
          { id: "w1", text: "Why does the bell work?", source: "child", status: "saved" },
          { id: "w2", text: "I have a question", source: "child", status: "saved" },
        ],
      }),
    ),
    "1 saved question",
  );
  assert.equal(chatProgressSummary(items()), "1 of 3 at Deeper");
  assert.equal(
    chatProgressSummary(
      items({
        core_shown: 0,
        goals: [
          { id: "g1", text: "Name the four parts.", priority: "core", status: "working", depth_shown: "basic", evidence: [], child_view: "" },
          { id: "g2", text: "Explain pairing.", priority: "core", status: "not_yet", depth_shown: "", evidence: [], child_view: "" },
          { id: "g3", text: "Predict extinction.", priority: "core", status: "not_yet", depth_shown: "", evidence: [], child_view: "" },
        ],
      }),
    ),
    "Basic on 1 of 3 · 0 of 3 at Deeper",
  );
  assert.equal(
    tutorSummary({
      overlay: {},
      learner: null,
      tutorConfig: null,
      blockType: "explanation",
    }),
    "Balanced · 4 · Steady · Warm",
  );
  assert.equal(
    tutorSummary({
      overlay: { child: { response_length: "bite_sized", communication_tone: "playful_and_curious" } },
      learner: null,
      tutorConfig: { blocks: { explanation: { explanation_depth: 5 } } },
      blockType: "explanation",
    }),
    "Shorter · 5 · Steady · Playful",
  );
});

test("the goals lesson rail and phone sheet use the accordion stack", () => {
  const rail = readFileSync(join(webRoot, "components/learn/items/GoalsSessionRail.tsx"), "utf8");
  const fold = readFileSync(join(webRoot, "components/learn/items/PanelFold.tsx"), "utf8");
  const tutor = readFileSync(join(webRoot, "components/KcTutor.tsx"), "utf8");
  const mobile = readFileSync(join(webRoot, "components/learn/LearnMobileTutor.tsx"), "utf8");
  const panel = readFileSync(join(webRoot, "components/learn/items/GoalsPanel.tsx"), "utf8");
  const css = readFileSync(join(webRoot, "app/globals.css"), "utf8");
  assert.match(rail, /Topic Goals/);
  assert.doesNotMatch(rail, /Key success/);
  assert.match(rail, /title="Tutor"/);
  assert.match(rail, /My Wonder Jar/);
  assert.match(rail, /How this chat is going/);
  assert.match(rail, /defaultOpen/);
  assert.match(rail, /onReachLevel/);
  assert.match(rail, /settingsOnly/);
  assert.match(fold, /aria-expanded/);
  assert.match(fold, /il-fold-sum/);
  assert.match(tutor, /<GoalsSessionRail/);
  assert.match(mobile, /<GoalsSessionRail/);
  assert.match(tutor, /onReachLevel/);
  assert.match(mobile, /onReachLevel/);
  assert.doesNotMatch(panel, /Get deeper/);
  assert.match(panel, /DEPTH_LEVELS/);
  assert.match(css, /\.il-fold/);
  assert.match(css, /\.il-fold-sum/);
});
