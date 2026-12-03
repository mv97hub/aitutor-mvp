import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

import { modelSchema } from "./kc-stage-schema.ts";

test("the component creator request drops maxItems before the model call", () => {
  const sent = modelSchema({
    type: "object",
    additionalProperties: false,
    properties: {
      misconceptions: { type: "array", maxItems: 0, items: { type: "string" } },
      blocks: {
        type: "array",
        items: {
          type: "object",
          properties: {
            data: {
              type: "object",
              properties: {
                choices: { type: "array", minItems: 2, maxItems: 5, items: { type: "string" } },
                passage_title: { type: "string", maxLength: 160 },
                num_choices: { type: "integer", minimum: 3, maximum: 5 },
              },
            },
          },
        },
      },
    },
    required: ["misconceptions", "blocks"],
  }) as {
    properties: {
      misconceptions: Record<string, unknown>;
      blocks: { items: { properties: { data: { properties: Record<string, Record<string, unknown>> } } } };
    };
  };

  assert.equal(sent.properties.misconceptions.maxItems, undefined);
  assert.equal(sent.properties.blocks.items.properties.data.properties.choices.maxItems, undefined);
  assert.equal(sent.properties.blocks.items.properties.data.properties.choices.minItems, undefined);
  assert.equal(sent.properties.blocks.items.properties.data.properties.passage_title.maxLength, undefined);
  assert.deepEqual(sent.properties.blocks.items.properties.data.properties.num_choices, { type: "integer" });
});

test("completeObject sends the stripped schema and surfaces a stream error", () => {
  const source = readFileSync(new URL("./kc-draft.ts", import.meta.url), "utf8");
  assert.match(source, /schema: jsonSchema\(modelSchema\(schema\) as JSONSchema7\)/);
  assert.match(source, /throw stageStreamFailure\(error, streamError\)/);
  assert.match(source, /maxOutputTokens: LESSON_TOKEN_LIMIT/);
  assert.doesNotMatch(source, /jsonSchema\(schema\)/);
});
