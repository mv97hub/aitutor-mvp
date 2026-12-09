import assert from "node:assert/strict";
import test from "node:test";

import { readFileSync } from "node:fs";

import {
  modelSchema,
  objectFromModelText,
  openRouterJsonParams,
  stageObjectResult,
  stageStreamFailure,
  UNREADABLE_OBJECT_REPLY,
} from "./kc-stage-schema.ts";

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

test("an OpenRouter object call asks for json_object and keeps the schema in the prompt", () => {
  const schema = { type: "object", properties: { outcomes: { type: "array" } }, required: ["outcomes"] };
  const params = {
    temperature: 0.3,
    responseFormat: { type: "json" as const, schema, name: "kc_course_stage", description: "One stage." },
    prompt: [{ role: "system", content: "Plan the blueprint." }, { role: "user", content: [{ type: "text", text: "Plan the course blueprint." }] }],
  };
  const sent = openRouterJsonParams(params);
  assert.equal(sent.responseFormat?.schema, undefined);
  assert.equal(sent.responseFormat?.type, "json");
  assert.equal(sent.responseFormat?.name, "kc_course_stage");
  assert.equal(params.responseFormat.schema, schema);
  const system = sent.prompt?.[0]?.content;
  assert.equal(typeof system, "string");
  assert.match(String(system), /Return one JSON object and no other text/);
  assert.match(String(system), /"outcomes"/);
  assert.equal(params.prompt[0]?.content, "Plan the blueprint.");
  assert.deepEqual(sent.prompt?.[1], params.prompt[1]);

  const plain = openRouterJsonParams({ responseFormat: { type: "text" }, prompt: params.prompt });
  assert.equal(plain.responseFormat?.type, "text");
  assert.equal(plain.prompt, params.prompt);
});

test("a fenced or wrapped object is read, and prose is not", () => {
  assert.deepEqual(objectFromModelText('```json\n{"outcomes":["Name a feeling."],"units":[]}\n```'), {
    outcomes: ["Name a feeling."],
    units: [],
  });
  assert.deepEqual(objectFromModelText('<think>planning</think>\nHere is the outline:\n{"title":"Signals"}'), {
    title: "Signals",
  });
  assert.deepEqual(objectFromModelText('{"units":[{"title":"Body",}],}'), { units: [{ title: "Body" }] });
  assert.equal(objectFromModelText("The outline has three units and a capstone."), undefined);
  assert.equal(objectFromModelText('{"units":[{"title":"Body"'), undefined);
});

test("an unparsed SDK reply becomes a plain sentence, and a checker error stays", () => {
  const sdk = new Error("No object generated: could not parse the response.");
  Object.assign(sdk, { text: 'Sure.\n```json\n{"outcomes":["Notice stress."]}\n```' });
  const recovered = stageObjectResult(sdk);
  assert.equal(recovered.ok, true);
  if (recovered.ok) assert.deepEqual(recovered.value, { outcomes: ["Notice stress."] });

  const prose = stageObjectResult(Object.assign(new Error("No object generated: could not parse the response."), { text: "I planned three units." }));
  assert.equal(prose.ok, false);
  if (!prose.ok) assert.equal(prose.error.message, UNREADABLE_OBJECT_REPLY);

  const checker = stageObjectResult(new Error("Write at least two course outcomes."));
  assert.equal(checker.ok, false);
  if (!checker.ok) assert.equal(checker.error.message, "Write at least two course outcomes.");

  const schemaMiss = stageObjectResult(new Error("No object generated: response did not match schema."));
  assert.equal(schemaMiss.ok, false);
  if (!schemaMiss.ok) assert.equal(schemaMiss.error.message, "No object generated: response did not match schema.");
});

test("the outline stage uses the OpenRouter JSON object request", () => {
  const source = readFileSync(new URL("./kc-stage-model.ts", import.meta.url), "utf8");
  assert.match(source, /usesOpenRouter\(model\)/);
  assert.match(source, /openRouterJsonParams\(params\)/);
  assert.match(source, /stageObjectResult\(surfaced\)/);
  assert.doesNotMatch(source, /tutor\/answer/);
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
