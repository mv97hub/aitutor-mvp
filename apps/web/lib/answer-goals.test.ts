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
const { POST } = await import("../app/api/kc/tutor/answer/route.ts");
hooks.deregister();

test("a goals turn makes one model call and posts the whole tutor object", async (t) => {
  const oldKey = process.env.OPENROUTER_API_KEY;
  t.after(() => {
    if (oldKey === undefined) delete process.env.OPENROUTER_API_KEY;
    else process.env.OPENROUTER_API_KEY = oldKey;
  });
  process.env.OPENROUTER_API_KEY = "offline-fixture";
  const model = "~deepseek/deepseek-flash-latest";
  const modelObject = {
    seen: { goals: [], help_requested: false, question_asked: false, wonder: "", off_course: false, affect: "engaged", skill_signals: [], profile_signals: [] },
    check_review: { reviewed: false, key_stands: true },
    reply: "What do you already think?",
    move: "chat",
    item_ids: [],
    revealed_item_ids: [],
    suggestions: [],
    quick_check: { present: false, item_ids: [], purpose: "recall", question: "", options: [], answer_text: "", why: "", correct_index: 0 },
    safety_flag: "none",
  };
  let modelCalls = 0;
  const posts: { path: string; body: Record<string, unknown> }[] = [];
  t.mock.method(globalThis, "fetch", async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = new URL(input instanceof Request ? input.url : String(input));
    if (url.hostname === "openrouter.ai") {
      modelCalls += 1;
      return Response.json({
        id: "offline",
        model,
        created: 1,
        choices: [{ index: 0, finish_reason: "stop", message: { role: "assistant", content: JSON.stringify(modelObject) } }],
        usage: { prompt_tokens: 11, completion_tokens: 4, total_tokens: 15 },
      });
    }
    const body = init?.body ? (JSON.parse(String(init.body)) as Record<string, unknown>) : {};
    posts.push({ path: url.pathname, body });
    if (url.pathname.endsWith("/turn")) {
      return Response.json({
        id: "lesson",
        recipe: "item_walk",
        revision: 1,
        tutor_model: model,
        messages: [],
        system_prompt: "Teach the goals.",
        response_schema: { type: "object" },
        temperature: 0.4,
        user_message: "hello",
      });
    }
    if (url.pathname.endsWith("/lesson")) {
      return Response.json({ id: "lesson", recipe: "item_walk", revision: 0, tutor_model: model, messages: [] });
    }
    if (url.pathname.endsWith("/decision")) {
      return Response.json({ id: "lesson", recipe: "item_walk", revision: 2, messages: [{ id: "m1", role: "assistant", content: modelObject.reply }] });
    }
    return Response.json({});
  });

  const response = await POST(
    new Request("http://harness.local/api/kc/tutor/answer", {
      method: "POST",
      body: JSON.stringify({ sessionId: "lesson", answer: "hello", model, turnId: "g1", revision: 0, intent: "check" }),
    }),
  );
  assert.equal(response.status, 200, await response.clone().text());
  assert.equal(modelCalls, 1);
  const turn = posts.find((item) => item.path.endsWith("/turn"));
  assert.equal(turn?.body.intent, "check");
  const decision = posts.find((item) => item.path.endsWith("/decision"));
  assert.equal(decision?.body.decision, "stay");
  assert.deepEqual(decision?.body.item_decision, modelObject);
  const usage = posts.filter((item) => item.path.endsWith("/token-usage"));
  assert.equal(usage.length, 1);
  assert.equal(usage[0]?.body.kind, "answer");
});

test("a refused present check retries once and posts the recovered question", async (t) => {
  const oldKey = process.env.OPENROUTER_API_KEY;
  t.after(() => {
    if (oldKey === undefined) delete process.env.OPENROUTER_API_KEY;
    else process.env.OPENROUTER_API_KEY = oldKey;
  });
  process.env.OPENROUTER_API_KEY = "offline-fixture";
  const model = "~deepseek/deepseek-flash-latest";
  const badCheck = {
    present: true,
    item_ids: ["g1"],
    purpose: "recall",
    question: "After training, what is the bell?",
    options: ["The conditioned stimulus", "Something else entirely"],
    answer_text: "The conditioned stimulus",
    why: "This option matches the lesson.",
    correct_index: 0,
  };
  const goodCheck = {
    ...badCheck,
    question: "What is the conditioned stimulus in this lesson?",
    options: ["The conditioned stimulus", "Something else entirely", "A third option here"],
  };
  const firstObject = {
    seen: { goals: [], help_requested: false, question_asked: false, wonder: "", off_course: false, affect: "engaged", skill_signals: [], profile_signals: [] },
    check_review: { reviewed: false, key_stands: true },
    reply: "Choose the option that best explains the bell.",
    move: "mcq",
    item_ids: ["g1"],
    revealed_item_ids: [],
    suggestions: [],
    quick_check: badCheck,
    safety_flag: "none",
  };
  const recoveredObject = { ...firstObject, reply: "Here is a fresh check.", quick_check: goodCheck };
  let modelCalls = 0;
  const posts: { path: string; body: Record<string, unknown> }[] = [];
  t.mock.method(globalThis, "fetch", async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = new URL(input instanceof Request ? input.url : String(input));
    if (url.hostname === "openrouter.ai") {
      modelCalls += 1;
      const payload = modelCalls === 1 ? firstObject : recoveredObject;
      return Response.json({
        id: "offline",
        model,
        created: 1,
        choices: [{ index: 0, finish_reason: "stop", message: { role: "assistant", content: JSON.stringify(payload) } }],
        usage: { prompt_tokens: 11, completion_tokens: 4, total_tokens: 15 },
      });
    }
    const body = init?.body ? (JSON.parse(String(init.body)) as Record<string, unknown>) : {};
    posts.push({ path: url.pathname, body });
    if (url.pathname.endsWith("/turn")) {
      return Response.json({
        id: "lesson",
        recipe: "item_walk",
        revision: 1,
        tutor_model: model,
        messages: [],
        system_prompt: "Teach the goals.",
        response_schema: { type: "object" },
        temperature: 0.4,
        user_message: "Quiz me with 1 question",
      });
    }
    if (url.pathname.endsWith("/quick-check/preview")) {
      return Response.json({ kept: false, reason: "option_count", question: badCheck.question });
    }
    if (url.pathname.endsWith("/lesson")) {
      return Response.json({ id: "lesson", recipe: "item_walk", revision: 0, tutor_model: model, messages: [] });
    }
    if (url.pathname.endsWith("/decision")) {
      return Response.json({
        id: "lesson",
        recipe: "item_walk",
        revision: 2,
        messages: [{ id: "m1", role: "assistant", content: recoveredObject.reply }],
        items: { open_check: { id: "chk_1", question: goodCheck.question, options: goodCheck.options, item_ids: ["g1"] } },
      });
    }
    return Response.json({});
  });

  const response = await POST(
    new Request("http://harness.local/api/kc/tutor/answer", {
      method: "POST",
      body: JSON.stringify({ sessionId: "lesson", answer: "Quiz me with 1 question", model, turnId: "g1", revision: 0, intent: "check" }),
    }),
  );
  assert.equal(response.status, 200, await response.clone().text());
  assert.equal(modelCalls, 2);
  const preview = posts.find((item) => item.path.endsWith("/quick-check/preview"));
  assert.equal(preview?.body.reply, firstObject.reply);
  const decision = posts.find((item) => item.path.endsWith("/decision"));
  assert.deepEqual(decision?.body.item_decision, recoveredObject);
  assert.equal(decision?.body.prior_dropped_check_reason, "option_count");
  assert.equal(decision?.body.prior_dropped_check_question, badCheck.question);
});

test("a walkthrough drop retries without promising a missing card", async (t) => {
  const oldKey = process.env.OPENROUTER_API_KEY;
  t.after(() => {
    if (oldKey === undefined) delete process.env.OPENROUTER_API_KEY;
    else process.env.OPENROUTER_API_KEY = oldKey;
  });
  process.env.OPENROUTER_API_KEY = "offline-fixture";
  const model = "~deepseek/deepseek-flash-latest";
  const droppedCheck = {
    present: true,
    item_ids: ["g1"],
    purpose: "recall",
    question: "Why does the bell start to mean food?",
    options: ["It was paired with food", "Something else entirely", "A third option here"],
    answer_text: "It was paired with food",
    why: "This option matches the lesson.",
    correct_index: 0,
  };
  const firstObject = {
    seen: { goals: [], help_requested: false, question_asked: false, wonder: "", off_course: false, affect: "engaged", skill_signals: [], profile_signals: [] },
    check_review: { reviewed: false, key_stands: true },
    reply: "The bell becomes a signal after pairing. Try the card.",
    move: "teach",
    item_ids: ["g1"],
    revealed_item_ids: [],
    suggestions: [],
    quick_check: droppedCheck,
    safety_flag: "none",
  };
  const recoveredObject = {
    ...firstObject,
    reply: "The bell becomes a signal after pairing. Tell me in a sentence what that means.",
    quick_check: { present: false, item_ids: [], purpose: "recall", question: "", options: [], answer_text: "", why: "", correct_index: 0 },
  };
  let modelCalls = 0;
  const retryBodies: string[] = [];
  const posts: { path: string; body: Record<string, unknown> }[] = [];
  t.mock.method(globalThis, "fetch", async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = new URL(input instanceof Request ? input.url : String(input));
    if (url.hostname === "openrouter.ai") {
      modelCalls += 1;
      if (modelCalls === 2) retryBodies.push(String(init?.body ?? ""));
      const payload = modelCalls === 1 ? firstObject : recoveredObject;
      return Response.json({
        id: "offline",
        model,
        created: 1,
        choices: [{ index: 0, finish_reason: "stop", message: { role: "assistant", content: JSON.stringify(payload) } }],
        usage: { prompt_tokens: 11, completion_tokens: 4, total_tokens: 15 },
      });
    }
    const body = init?.body ? (JSON.parse(String(init.body)) as Record<string, unknown>) : {};
    posts.push({ path: url.pathname, body });
    if (url.pathname.endsWith("/turn")) {
      return Response.json({
        id: "lesson",
        recipe: "item_walk",
        revision: 1,
        tutor_model: model,
        messages: [],
        system_prompt: "Teach the goals.",
        response_schema: { type: "object" },
        temperature: 0.4,
        user_message: "Help me get deeper on the bell.",
      });
    }
    if (url.pathname.endsWith("/quick-check/preview")) {
      return Response.json({ kept: false, reason: "intent_deeper", question: droppedCheck.question });
    }
    if (url.pathname.endsWith("/lesson")) {
      return Response.json({ id: "lesson", recipe: "item_walk", revision: 0, tutor_model: model, messages: [] });
    }
    if (url.pathname.endsWith("/decision")) {
      return Response.json({
        id: "lesson",
        recipe: "item_walk",
        revision: 2,
        messages: [{ id: "m1", role: "assistant", content: recoveredObject.reply }],
        items: {},
      });
    }
    return Response.json({});
  });

  const response = await POST(
    new Request("http://harness.local/api/kc/tutor/answer", {
      method: "POST",
      body: JSON.stringify({
        sessionId: "lesson",
        answer: "Help me get deeper on the bell.",
        model,
        turnId: "walk-1",
        revision: 0,
        intent: "deeper",
      }),
    }),
  );
  assert.equal(response.status, 200, await response.clone().text());
  assert.equal(modelCalls, 2);
  assert.equal(retryBodies.length, 1);
  assert.match(retryBodies[0] ?? "", /Do not attach a quick_check/);
  assert.match(retryBodies[0] ?? "", /Do not tell the learner to try a card/);
  assert.doesNotMatch(retryBodies[0] ?? "", /Ask the learner to choose from the card/);
  const decision = posts.find((item) => item.path.endsWith("/decision"));
  assert.equal(decision?.body.prior_dropped_check_reason, "intent_deeper");
  assert.deepEqual(decision?.body.item_decision, recoveredObject);
});
