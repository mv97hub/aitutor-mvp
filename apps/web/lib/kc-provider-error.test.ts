import assert from "node:assert/strict";
import test from "node:test";

import {
  BUSY_RETRY_WAITS_MS,
  parentModelFailure,
  providerErrorKind,
  providerRetryWait,
  runModelAttempt,
  runStage,
  type StageEvent,
} from "./kc-stage.ts";

const bundle = { model: "gpt-4.1", system_prompt: "Write it.", user_prompt: "Go.", schema: {} };

test("provider failures sort into a bad reply, a busy provider, or a bad key", () => {
  assert.equal(providerErrorKind(new Error("Write the brief as one paragraph of 4 to 7 sentences.")), "reply");
  assert.equal(providerErrorKind(new Error("The model reply could not be read.")), "reply");
  assert.equal(providerErrorKind(new Error("Rate limit reached. Try again later.")), "busy");
  assert.equal(providerErrorKind(new Error("socket hang up")), "busy");
  assert.equal(providerErrorKind(new Error("connect ECONNRESET")), "busy");
  assert.equal(providerErrorKind(new Error("Incorrect API key provided.")), "key");
  assert.equal(
    providerErrorKind(new Error("OPENAI_API_KEY is not set. Copy .env.example to apps/web/.env.local.")),
    "key",
  );

  assert.equal(providerRetryWait("reply", 0), 0);
  assert.equal(providerRetryWait("reply", 1), null);
  assert.equal(providerRetryWait("reply", 2, 4), 0);
  assert.equal(providerRetryWait("reply", 3, 4), null);
  assert.equal(providerRetryWait("busy", 0), BUSY_RETRY_WAITS_MS[0]);
  assert.equal(providerRetryWait("busy", 1), BUSY_RETRY_WAITS_MS[1]);
  assert.equal(providerRetryWait("busy", 2), null);
  assert.equal(providerRetryWait("key", 0), null);

  assert.equal(parentModelFailure("key", new Error("Copy .env.example and set OPENAI_API_KEY.")), "This model could not be used. Please tell the person who runs this site.");
  assert.doesNotMatch(parentModelFailure("key", new Error("Copy .env.example")), /\.env|OPENAI_API_KEY/);
  assert.match(parentModelFailure("busy", new Error("429")), /busy/);
  assert.equal(parentModelFailure("reply", new Error("Write the brief as one paragraph of 4 to 7 sentences.")), "Write the brief as one paragraph of 4 to 7 sentences.");
  assert.equal(
    parentModelFailure("reply", new Error("No object generated: could not parse the response.")),
    "The model reply could not be read.",
  );
  assert.doesNotMatch(
    parentModelFailure("reply", "No object generated: could not parse the response."),
    /No object generated|could not parse/i,
  );
  assert.equal(
    parentModelFailure("reply", new Error("No object generated: response did not match schema.")),
    "The model reply could not be read.",
  );
});

test("a busy provider waits before each retry and does not put that error in the prompt", async () => {
  const waits: number[] = [];
  const instructions: string[] = [];
  const events: StageEvent[] = [];
  let calls = 0;
  await assert.rejects(
    runStage(
      { stage: "brief", unit: null },
      {
        bundle: async () => bundle,
        generate: async (input) => {
          calls += 1;
          instructions.push(input.instructions);
          throw new Error("429 Too many requests");
        },
        store: async () => {
          throw new Error("store should not run");
        },
        wait: async (ms) => {
          waits.push(ms);
        },
      },
      (event) => events.push(event),
    ),
    /429/,
  );
  assert.equal(calls, 3);
  assert.deepEqual(waits, [...BUSY_RETRY_WAITS_MS]);
  assert.equal(instructions.length, 3);
  for (const text of instructions) assert.doesNotMatch(text, /429|rate limit/i);
  const retries = events.filter((event) => event.type === "retry");
  assert.equal(retries.length, 2);
  assert.equal(retries[0]?.type === "retry" ? retries[0].wait : 0, BUSY_RETRY_WAITS_MS[0]);
  assert.equal(retries[1]?.type === "retry" ? retries[1].kind : "", "busy");
});

test("lesson goals can try a bad reply four times", async () => {
  let calls = 0;
  await assert.rejects(
    runModelAttempt(
      {
        replyAttempts: 4,
        generate: async () => {
          calls += 1;
          throw new Error("g1 needs one to three success checks.");
        },
        accept: async (result) => result,
        wait: async () => undefined,
      },
      () => {},
    ),
    /success checks/,
  );
  assert.equal(calls, 4);
});

test("a bad reply is tried once more and the reason is passed back in", async () => {
  const notes: string[] = [];
  const waits: number[] = [];
  const stored = await runModelAttempt(
    {
      generate: async (note) => {
        notes.push(note);
        if (notes.length === 1) throw new Error("Name the course from what the parent wrote.");
        return { title: "Rivers", goal: "Explain the water cycle.", interests: "" };
      },
      accept: async (result) => result,
      wait: async (ms) => {
        waits.push(ms);
      },
    },
    () => {},
  );
  assert.deepEqual(notes, ["", "The previous reply was rejected. Name the course from what the parent wrote."]);
  assert.deepEqual(waits, [0]);
  assert.equal((stored as { title: string }).title, "Rivers");
});

test("a bad key stops at once", async () => {
  let calls = 0;
  await assert.rejects(
    runStage(
      { stage: "brief", unit: null },
      {
        bundle: async () => bundle,
        generate: async () => {
          calls += 1;
          throw new Error("Incorrect API key provided.");
        },
        store: async () => {
          throw new Error("store should not run");
        },
        wait: async () => {
          throw new Error("a key error must not wait");
        },
      },
      () => {},
    ),
    /Incorrect API key/,
  );
  assert.equal(calls, 1);
});
