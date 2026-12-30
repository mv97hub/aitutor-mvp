import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

import { DEFAULT_KC_TUTOR_CONFIG, kcTutorConfigFrom, OVERARCHING_FIELDS } from "./kc-tutor-config.ts";

test("defaults cover overarching settings", () => {
  assert.equal(OVERARCHING_FIELDS.length, 10);
  assert.equal(DEFAULT_KC_TUTOR_CONFIG.overarching.orient_framing, "elaborate_outline");
  assert.equal(DEFAULT_KC_TUTOR_CONFIG.overarching.instructional_stance, "guided_discovery");
  assert.equal(DEFAULT_KC_TUTOR_CONFIG.overarching.scaffolding_escalation, "progressive_nudge_then_scaffold");
  assert.equal(DEFAULT_KC_TUTOR_CONFIG.overarching.prerequisite_support_policy, "inline_micro_recap");
  assert.equal(DEFAULT_KC_TUTOR_CONFIG.overarching.explanation_depth, 4);
  assert.equal(DEFAULT_KC_TUTOR_CONFIG.overarching.check_in_prompt_style, "questions_or_elaborate");
  assert.equal("blocks" in DEFAULT_KC_TUTOR_CONFIG, false);
});

test("a saved override is kept and an invalid value falls back", () => {
  const config = kcTutorConfigFrom({
    overarching: {
      stay_on_course: "strict",
      orient_framing: "nope",
      encouragement_style: "brief_confirm",
      close_summary_depth: "elaborate_strengths_and_weaknesses",
      explanation_depth: 2,
    },
    blocks: { mcq: { max_retry_attempts: 4 } },
  });
  assert.equal(config.overarching.stay_on_course, "strict");
  assert.equal(config.overarching.orient_framing, "elaborate_outline");
  assert.equal(config.overarching.encouragement_style, "matter_of_fact_confirm");
  assert.equal(config.overarching.close_summary_depth, "diagnostic_strengths_and_gaps");
  assert.equal(config.overarching.explanation_depth, 2);
  assert.equal("blocks" in config, false);
});

test("admin Layer 4 shows explanation depth and check-in", () => {
  const source = readFileSync(new URL("../components/admin/AgentCustomizations.tsx", import.meta.url), "utf8");
  assert.match(source, /"explanation_depth"/);
  assert.match(source, /"check_in_prompt_style"/);
});
