import assert from "node:assert/strict";
import test from "node:test";

import { modelSchema, stageStreamFailure } from "./kc-stage-schema.ts";

test("the brief schema sent to the model has no maxItems", () => {
  const sent = modelSchema({
    type: "object",
    additionalProperties: false,
    properties: {
      brief: { type: "string" },
      questions: { type: "array", maxItems: 2, items: { type: "string" } },
      maximum: { type: "number", minimum: 0, maximum: 3 },
    },
    required: ["brief", "questions", "maximum"],
  }) as {
    properties: Record<string, Record<string, unknown>>;
    required: string[];
  };
  assert.equal(sent.properties.questions.maxItems, undefined);
  assert.deepEqual(sent.properties.questions.items, { type: "string" });
  assert.deepEqual(sent.properties.maximum, { type: "number" });
  assert.deepEqual(sent.required, ["brief", "questions", "maximum"]);
});

test("mastery bounds stay off the strict schema and the claim shape stays", () => {
  const sent = modelSchema({
    type: "object",
    properties: {
      claims: { type: "array", minItems: 2, maxItems: 3, items: { type: "object", properties: { statement: { type: "string" } } } },
      target_level: { type: "integer", minimum: 0, maximum: 3 },
    },
    required: ["claims", "target_level"],
  }) as { properties: Record<string, Record<string, unknown>> };
  assert.deepEqual(sent.properties.claims, {
    type: "array",
    items: { type: "object", properties: { statement: { type: "string" } } },
  });
  assert.deepEqual(sent.properties.target_level, { type: "integer" });
});

test("an empty stream surfaces the provider error instead of no output", () => {
  const provider = new Error("Invalid schema for response_format 'kc_course_stage': 'maxItems' is not permitted.");
  const hidden = new Error("No output generated. Check the stream for errors.");
  assert.equal(stageStreamFailure(hidden, provider), provider);
  assert.equal(stageStreamFailure(new Error("No output generated. The model stream ended without a finish chunk."), provider).message, provider.message);
  assert.equal(stageStreamFailure(hidden, undefined).message, hidden.message);
  assert.equal(stageStreamFailure(new Error("Write the brief as one paragraph of 4 to 7 sentences."), provider).message, "Write the brief as one paragraph of 4 to 7 sentences.");
  assert.equal(stageStreamFailure("nope", undefined).message, "The model reply could not be read.");
});
