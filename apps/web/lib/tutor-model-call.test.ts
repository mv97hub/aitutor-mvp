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
const { tutorCallMessages, tutorCallPrompt, tutorLessonCallSettings } = await import("./tutor-model-call.ts");
hooks.deregister();

test("the stable teaching prefix stays in instructions", () => {
  const prompt = "Safety rules.\n\nHow to teach\nKeep going.\n\nThis turn\nAsk one question.\n\nWhat just happened\nThe learner answered.";
  const call = tutorCallPrompt(prompt, "I think the bell is a signal.");
  assert.equal(call.instructions, "Safety rules.\n\nHow to teach\nKeep going.");
  assert.match(call.prompt, /^This turn\n/);
  assert.match(call.prompt, /I think the bell is a signal\.$/);
  assert.equal(`${call.instructions}\n\n${call.prompt.replace(/\n\nI think the bell is a signal\.$/, "")}`, prompt);
});

test("the model call includes prior tutor and child lesson lines", () => {
  const prompt = "Safety rules.\n\nHow to teach\nKeep going.\n\nThis turn\nAsk one question.";
  const call = tutorCallMessages(prompt, "The food makes the dog salivate.", [
    { role: "assistant", content: "Hello. What do you already think?" },
    { role: "user", content: "I think the bell makes the dog hungry." },
    { role: "assistant", content: "The bell starts as a signal that meant nothing." },
  ]);
  assert.equal(call.messages.length, 4);
  assert.equal(call.messages[0]?.content, "Hello. What do you already think?");
  assert.equal(call.messages[1]?.content, "I think the bell makes the dog hungry.");
  assert.equal(call.messages[2]?.role, "assistant");
  assert.match(call.messages[3]?.content || "", /The food makes the dog salivate\.$/);
});

test("GPT-6 Luna lesson turns use low reasoning effort", () => {
  assert.deepEqual(tutorLessonCallSettings("gpt-6-luna", 0.4), { reasoning: "low" });
  assert.deepEqual(tutorLessonCallSettings("gpt-4.1", 0.4), { temperature: 0.4 });
  assert.deepEqual(tutorLessonCallSettings("~deepseek/deepseek-flash-latest", 0.4), { temperature: 0.4 });
});
