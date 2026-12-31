import assert from "node:assert/strict";
import { registerHooks } from "node:module";
import test from "node:test";

const hooks = registerHooks({
  resolve(specifier, context, next) {
    return specifier.startsWith("@/lib/")
      ? next(new URL("./" + specifier.slice("@/lib/".length) + ".ts", import.meta.url).href, context)
      : next(specifier, context);
  },
});
const { tutorCallPrompt } = await import("./tutor-model-call.ts");
hooks.deregister();

test("the stable teaching prefix stays in instructions", () => {
  const prompt = "Safety rules.\n\nHow to teach\nKeep going.\n\nThis turn\nAsk one question.\n\nWhat just happened\nThe learner answered.";
  const call = tutorCallPrompt(prompt, "I think the bell is a signal.");
  assert.equal(call.instructions, "Safety rules.\n\nHow to teach\nKeep going.");
  assert.match(call.prompt, /^This turn\n/);
  assert.match(call.prompt, /I think the bell is a signal\.$/);
  assert.equal(`${call.instructions}\n\n${call.prompt.replace(/\n\nI think the bell is a signal\.$/, "")}`, prompt);
});
