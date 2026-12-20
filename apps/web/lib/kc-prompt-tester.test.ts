import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

import { LAYER_FIELDS, LAYER_HEADINGS } from "./kc-layer-fields.ts";
import type { KcComponent, KcCourse } from "./kc.ts";
import type { Student } from "./types.ts";
import {
  DEFAULT_TUTOR_PROFILE,
  READ_ONLY_DERIVED,
  applyChild,
  applyResult,
  applyUnit,
  blocksForUnit,
  choiceForMove,
  coursePosition,
  emptyTesterValues,
  FIELD_OPTIONS,
  fieldsForLayer,
  formFields,
  isReadOnly,
  prerequisiteStatus,
  testerPayload,
} from "./kc-prompt-tester.ts";

function component(overrides: Partial<KcComponent> = {}): KcComponent {
  return {
    id: "unit-1",
    code: "angles",
    title: "Angle sum",
    description: "Why a triangle's angles add up.",
    outline: "",
    topics: [],
    kc_type: "conceptual",
    target: true,
    core_truth: "The angles add to 180.",
    rubric: ["States 180."],
    misconceptions: [{ wrong_move: "They add to 90.", broken_kc: "right-angle" }],
    prerequisite_codes: ["lines"],
    encompasses_codes: ["polygons"],
    type_fields: { transfer_case: "a quadrilateral", case_a: "thin", case_b: "wide" },
    marked_complete: false,
    missing: [],
    history: "",
    ...overrides,
  };
}

function course(overrides: Partial<KcCourse> = {}): KcCourse {
  const first = component();
  const second = component({
    id: "unit-2",
    code: "exterior",
    title: "Exterior angle",
    kc_type: "factual",
    prerequisite_codes: [],
    type_fields: { fact: "An exterior angle equals the far interior angles." },
  });
  return {
    id: "course-1",
    code: "geometry",
    title: "Triangles",
    description: "See why the angles add up.",
    audience: "12-14",
    kind: "mastery",
    minutes: null,
    ready: false,
    history: "",
    components: [first, second],
    patches: [component({ id: "patch-1", code: "patch", title: "Lines", target: false })],
    ...overrides,
  };
}

test("layer headings keep their numbers", () => {
  assert.deepEqual([...LAYER_HEADINGS], [
    "Safety",
    "Layer 1, Component",
    "Layer 2, Child",
    "Layer 3, Voice",
    "Layer 4, Guidance",
    "Layer 5, Encouragement",
    "Layer 6, Metacognition",
    "Layer 7, Feedback loop",
  ]);
  assert.deepEqual(
    LAYER_HEADINGS.flatMap((heading) => fieldsForLayer(heading).map((field) => field.layer)),
    formFields().map((field) => field.layer),
  );
});

test("the form skips the model and keeps computed fields read-only", () => {
  assert.equal(formFields().some((field) => field.name === "Model"), false);
  assert.equal(formFields().some((field) => field.name === "AI Model"), true);
  assert.deepEqual([...READ_ONLY_DERIVED], [
    "Move name",
    "Evidence",
  ]);
  for (const name of READ_ONLY_DERIVED) {
    assert.equal(isReadOnly(name), true);
    assert.equal(LAYER_FIELDS.find((field) => field.name === name)?.kind, "Derived");
  }
  const payload = testerPayload(emptyTesterValues(DEFAULT_TUTOR_PROFILE), { fact: "kept" });
  assert.equal("effective_struggle_window" in payload, false);
  assert.equal("move_name" in payload, false);
  assert.equal("asks_why" in payload, false);
  assert.equal(payload.unit_close, "no");
  assert.equal(payload.persona, "coach");
  assert.equal(payload.tutor_model, "gpt-6-luna");
  assert.equal(payload.vocabulary_register, "adaptive_to_child");
  assert.equal(payload.interest_weaving, "subtle_natural");
  assert.equal(payload.humor_and_wit, "light_warm");
  assert.equal(payload.instructional_stance, "guided_discovery");
  assert.equal(payload.scaffolding_escalation, "progressive_nudge_then_scaffold");
  assert.equal(payload.prerequisite_support_policy, "inline_micro_recap");
  assert.deepEqual(payload.type_fields, { fact: "kept" });
  assert.deepEqual(payload.blocks, []);
});

test("the prompt tester previews the unit's catalog block fields", () => {
  const unit = component({
    blocks: [
      {
        id: "blk-1",
        type: "retrieval_check",
        data: {
          recall_prompt: "What do the angles add to?",
          expected_fact: "180 degrees",
          elaborative_why_prompt: "Why a straight line?",
          expected_why_rationale: "The exterior walk turns halfway.",
        },
      },
    ],
  });
  const blocks = blocksForUnit(unit);
  assert.equal(blocks[0]?.type, "retrieval_check");
  assert.equal(blocks[0]?.data.recall_prompt, "What do the angles add to?");
  const payload = testerPayload(applyUnit(emptyTesterValues(), course({ components: [unit] }), unit), {}, blocks);
  assert.equal(payload.blocks[0]?.data.expected_fact, "180 degrees");
  assert.equal(payload.kc_type, "retrieval_check");
});

test("choosing a unit fills layer 1 from that course and component", () => {
  const picked = course();
  const unit = picked.components[0];
  assert.ok(unit);
  const values = applyUnit(emptyTesterValues(), picked, unit);
  assert.equal(values["Course title"], "Triangles");
  assert.equal(values["Course description"], "See why the angles add up.");
  assert.equal(values.Audience, "12-14");
  assert.equal(values.Kind, "mastery");
  assert.equal(values["Component title"], "Angle sum");
  assert.equal(values["Component code"], "angles");
  assert.equal(values["Component description"], "Why a triangle's angles add up.");
  assert.equal(values.Type, "case_study");
  assert.equal(values["Core truth"], "The angles add to 180.");
  assert.equal(values["Rubric lines"], "States 180.");
  assert.equal(values.Misconceptions, "They add to 90. -> right-angle");
  assert.equal(values["Prerequisite codes"], "lines");
  assert.equal(values["Encompass codes"], "polygons");
  assert.equal(values["Transfer case"], "a quadrilateral");
  assert.equal(values.Counterfactual, "");
  assert.equal(values["Prerequisite status"], "lines: unknown");
  assert.equal(coursePosition(picked, "unit-1"), "1 of 2; previous: none; next: Exterior angle");
  assert.equal(values["Course position"], "1 of 2; previous: none; next: Exterior angle");
  assert.equal(values["Choice widget"], "yes");
  assert.equal(values.Persona, DEFAULT_TUTOR_PROFILE.persona);
  assert.equal(values["Unit close"], "no");
  const second = picked.components[1];
  assert.ok(second);
  assert.equal(choiceForMove("retrieval_check", 1), "no");
  assert.equal(choiceForMove("mcq", 1), "yes");
  assert.equal(choiceForMove("case_study", 1), "yes");
  assert.equal(coursePosition(picked, "patch-1"), "Patch");
  assert.equal(prerequisiteStatus(["lines", ""]), "lines: unknown");
});

function child(overrides: Partial<Student> = {}): Student {
  return {
    id: "child-1",
    slug: "ada",
    display_name: "Ada",
    age: 11,
    age_band: "9-11",
    reading_level: "middle-grade",
    modality: "visual",
    interests: ["kites", "maps"],
    tutor_persona: "curious-co-explorer",
    tutor_lexicon: "middle-grade-vivid",
    tutor_metaphors: "playground-sports",
    tutor_sidekick: "bumbling-partner",
    tutor_socratic_strictness: "balanced",
    tutor_struggle_window: "minimum",
    tutor_anti_spoiler: true,
    tutor_pacing: "short-turns-one-question",
    ...overrides,
  };
}

test("choosing a child fills the layer 2 settings and leaves session fields", () => {
  const values = emptyTesterValues();
  values["Course title"] = "Triangles";
  values.Persona = "tactical-coach";
  values["Attempts on this move"] = "2";
  values["Hint tier already given"] = "scaffold";
  values["Component status"] = "fragile";
  values.Stability = "0.4";
  values["Last answer"] = "90 degrees";
  values["Last misconception"] = "right angle";
  values["Minutes used"] = "6";
  values["Support band"] = "stretch";
  const filled = applyChild(values, child());
  assert.equal(filled["Display name"], "Ada");
  assert.equal(filled["AI Model"], "gpt-6-luna");
  assert.equal(filled.Age, "11");
  assert.equal(filled["Grade band"], "middle_school");
  assert.equal(filled["Reading level"], "middle-grade");
  assert.equal(filled["Response length"], "balanced");
  assert.equal(filled["Expression style"], "short_phrases");
  assert.equal(filled["Explanation style"], "visual_spatial");
  assert.equal(filled.Modality, "visual");
  assert.equal(filled["Challenge appetite"], "steady");
  assert.equal(filled["Communication tone"], "warm_and_encouraging");
  assert.equal(filled["Learning support"], "none");
  assert.equal(filled["Interest tags"], "");
  assert.equal(filled.Interests, "kites, maps");
  assert.equal(filled["Course title"], "Triangles");
  assert.equal(filled.Persona, "tactical-coach");
  assert.equal(filled["Attempts on this move"], "2");
  assert.equal(filled["Hint tier already given"], "scaffold");
  assert.equal(filled["Component status"], "fragile");
  assert.equal(filled.Stability, "0.4");
  assert.equal(filled["Last answer"], "90 degrees");
  assert.equal(filled["Last misconception"], "right angle");
  assert.equal(filled["Minutes used"], "6");
  assert.equal(filled["Support band"], "stretch");
  const blank = applyChild(values, child({ age: null, reading_level: "", modality: "", interests: [] }));
  assert.equal(blank.Age, "");
  assert.equal(blank["Reading level"], "");
  assert.equal(blank.Modality, "");
  assert.equal(blank.Interests, "");
  assert.equal(blank["Attempts on this move"], "2");
  filled.Age = "15";
  filled["Display name"] = "Edited";
  const body = testerPayload(filled);
  assert.equal(body.age, 15);
  assert.equal(body.display_name, "Edited");
  assert.equal(body.reading_level, "middle-grade");
  assert.deepEqual(body.interests, ["kites", "maps"]);
  assert.equal(body.attempts, 2);
  assert.equal(body.support_band, "stretch");
});

test("the payload keeps edited Layer 3, Layer 4, and unit close fields", () => {
  const values = emptyTesterValues();
  values["Instructional stance"] = "direct_instruction_first";
  values["Vocabulary register"] = "academic_precision";
  values["Unit close"] = "yes";
  values["Rubric lines"] = "States 180.\nNames the triangle.";
  values.Misconceptions = "They add to 90. -> right-angle";
  values.Interests = "kites, maps";
  const body = testerPayload(values);
  assert.equal(body.instructional_stance, "direct_instruction_first");
  assert.equal(body.vocabulary_register, "academic_precision");
  assert.equal(body.unit_close, "yes");
  assert.deepEqual(body.rubric, ["States 180.", "Names the triangle."]);
  assert.deepEqual(body.misconceptions, [{ wrong_move: "They add to 90.", broken_kc: "right-angle" }]);
  assert.deepEqual(body.interests, ["kites", "maps"]);
  const shown = applyResult(values, {
    system_prompt: "prompt",
    move_name: "Retrieve",
    evidence: "fact",
  });
  assert.equal(shown["Move name"], "Retrieve");
  assert.equal(shown.Evidence, "fact");
});

test("the page posts to the read-only route and the menu link is the tester", () => {
  const page = readFileSync(new URL("../app/kc-prompt-tester/page.tsx", import.meta.url), "utf8");
  const component = readFileSync(new URL("../components/KcPromptTester.tsx", import.meta.url), "utf8");
  assert.match(page, /\/kc\/courses/);
  assert.match(page, /\/students/);
  assert.doesNotMatch(page, /\/kc\/tutor\/courses/);
  assert.match(component, /LAYER_HEADINGS\.map/);
  assert.match(component, /aria-label="Child"/);
  assert.match(component, /aria-label="Block"/);
  assert.match(component, /role="tablist"/);
  assert.match(component, /useState<\(typeof LAYER_HEADINGS\)\[number\]>\("Layer 1, Component"\)/);
  assert.match(component, /form="kc-prompt-form"/);
  assert.match(component, /Block \$\{index \+ 1\} of \$\{blocks\.length\}/);
  assert.match(component, /applyChild/);
  assert.match(component, /<output/);
  assert.match(component, /\/kc\/prompt-tester/);
  assert.match(component, /field\.kind === "Derived"/);
  assert.doesNotMatch(component, /<h2>Safety<\/h2>/);
  const css = readFileSync(new URL("../app/globals.css", import.meta.url), "utf8");
  const tabs = css.slice(css.indexOf(".kc-prompt-tab {"), css.indexOf(".kc-prompt-columns"));
  assert.ok(tabs.length > 0);
  assert.match(tabs, /background: #e8eef5/);
  assert.match(tabs, /border: 1px solid #d2dce6/);
  assert.match(tabs, /box-shadow: none/);
  assert.match(tabs, /\.kc-prompt-tab:hover[\s\S]*background: #d5e0ec/);
  assert.match(tabs, /\.kc-prompt-tab\.is-active[\s\S]*background: #c5d3e3/);
});

test("GPT-6 Luna is a prompt tester choice and is sent as gpt-6-luna", () => {
  assert.deepEqual(
    FIELD_OPTIONS["AI Model"]?.find(([id]) => id === "gpt-6-luna"),
    ["gpt-6-luna", "GPT-6 Luna"],
  );
  const values = emptyTesterValues();
  values["AI Model"] = "gpt-6-luna";
  assert.equal(testerPayload(values).tutor_model, "gpt-6-luna");
  const filled = applyChild(values, child({ tutor_model: "gpt-6-luna" }));
  assert.equal(filled["AI Model"], "gpt-6-luna");
});
