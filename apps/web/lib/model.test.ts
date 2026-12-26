import assert from "node:assert/strict";
import test from "node:test";

import { GPT6_LUNA_MODEL } from "./kc-models.ts";
import { DEFAULT_OPENAI_MODEL, openaiModelName } from "./model.ts";

test("kid chat defaults to GPT-6 Luna and OPENAI_MODEL still overrides it", () => {
  const previous = process.env.OPENAI_MODEL;
  try {
    delete process.env.OPENAI_MODEL;
    assert.equal(DEFAULT_OPENAI_MODEL, GPT6_LUNA_MODEL);
    assert.equal(DEFAULT_OPENAI_MODEL, "gpt-6-luna");
    assert.equal(openaiModelName(), "gpt-6-luna");

    process.env.OPENAI_MODEL = "  gpt-4o-mini  ";
    assert.equal(openaiModelName(), "gpt-4o-mini");

    process.env.OPENAI_MODEL = "   ";
    assert.equal(openaiModelName(), "gpt-6-luna");
  } finally {
    if (previous === undefined) delete process.env.OPENAI_MODEL;
    else process.env.OPENAI_MODEL = previous;
  }
});
