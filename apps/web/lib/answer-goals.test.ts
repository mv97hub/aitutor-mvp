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

function openRouterReply(model: string, payload: unknown, stream: boolean) {
  const content = JSON.stringify(payload);
  if (!stream) {
    return Response.json({
      id: "offline",
      model,
      created: 1,
      choices: [{ index: 0, finish_reason: "stop", message: { role: "assistant", content } }],
      usage: { prompt_tokens: 11, completion_tokens: 4, total_tokens: 15 },
    });
  }
  const chunk = (delta: Record<string, unknown>, finish: string | null, usage?: Record<string, number>) =>
    `data: ${JSON.stringify({
      id: "offline",
      model,
      created: 1,
      choices: [{ index: 0, delta, finish_reason: finish }],
      ...(usage ? { usage } : {}),
    })}\n\n`;
  const body =
    chunk({ role: "assistant", content: "" }, null) +
    chunk({ content }, null) +
    chunk({}, "stop", { prompt_tokens: 11, completion_tokens: 4, total_tokens: 15 }) +
    "data: [DONE]\n\n";
  return new Response(body, { headers: { "Content-Type": "text/event-stream" } });
}

async function waitFor(check: () => boolean) {
  for (let i = 0; i < 40; i += 1) {
    if (check()) return;
    await new Promise((resolve) => setTimeout(resolve, 25));
  }
}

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
      const payload = init?.body ? (JSON.parse(String(init.body)) as { stream?: boolean }) : {};
      return openRouterReply(model, modelObject, Boolean(payload.stream));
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
    if (url.pathname.endsWith("/turn/complete")) {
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
  const decision = posts.find((item) => item.path.endsWith("/turn/complete"));
  assert.equal(decision?.body.decision, "stay");
  assert.deepEqual(decision?.body.item_decision, modelObject);
  assert.equal(decision?.body.model, model);
  assert.equal(posts.some((item) => item.path.endsWith("/token-usage")), false);
  assert.equal(posts.some((item) => item.path.endsWith("/model-prompts")), false);
});

test("a refused present check is dropped without a second model call", async (t) => {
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
  let modelCalls = 0;
  const posts: { path: string; body: Record<string, unknown> }[] = [];
  t.mock.method(globalThis, "fetch", async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = new URL(input instanceof Request ? input.url : String(input));
    if (url.hostname === "openrouter.ai") {
      modelCalls += 1;
      const payload = init?.body ? (JSON.parse(String(init.body)) as { stream?: boolean }) : {};
      return openRouterReply(model, firstObject, Boolean(payload.stream));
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
    if (url.pathname.endsWith("/lesson")) {
      return Response.json({ id: "lesson", recipe: "item_walk", revision: 0, tutor_model: model, messages: [] });
    }
    if (url.pathname.endsWith("/turn/complete")) {
      return Response.json({
        id: "lesson",
        recipe: "item_walk",
        revision: 2,
        messages: [{ id: "m1", role: "assistant", content: "I could not open that check. Type a sentence that answers the question." }],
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
  assert.equal(modelCalls, 1);
  assert.equal(posts.some((item) => item.path.endsWith("/quick-check/preview")), false);
  const decision = posts.find((item) => item.path.endsWith("/turn/complete"));
  assert.deepEqual(decision?.body.item_decision, firstObject);
});

test("a streamed goals reply is sent before the session event and hides the check answer", async (t) => {
  const oldKey = process.env.OPENROUTER_API_KEY;
  t.after(() => {
    if (oldKey === undefined) delete process.env.OPENROUTER_API_KEY;
    else process.env.OPENROUTER_API_KEY = oldKey;
  });
  process.env.OPENROUTER_API_KEY = "offline-fixture";
  const model = "~deepseek/deepseek-flash-latest";
  const modelObject = {
    reply: "The conditioned stimulus is the answer.",
    safety_flag: "none",
    quick_check: {
      present: true,
      item_ids: ["g1"],
      purpose: "recall",
      question: "After training, what is the bell?",
      options: ["The conditioned stimulus", "Something else entirely", "A third option here"],
      answer_text: "The conditioned stimulus",
      why: "This option matches the lesson.",
      correct_index: 0,
      depth: "basic",
    },
    seen: { goals: [], help_requested: false, question_asked: false, wonder: "", off_course: false, affect: "engaged", skill_signals: [], profile_signals: [] },
  };
  t.mock.method(globalThis, "fetch", async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = new URL(input instanceof Request ? input.url : String(input));
    if (url.hostname === "openrouter.ai") {
      const payload = init?.body ? (JSON.parse(String(init.body)) as { stream?: boolean }) : {};
      return openRouterReply(model, modelObject, Boolean(payload.stream));
    }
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
        user_message: "Quiz me",
      });
    }
    if (url.pathname.endsWith("/lesson")) {
      return Response.json({ id: "lesson", recipe: "item_walk", revision: 0, tutor_model: model, messages: [] });
    }
    if (url.pathname.endsWith("/turn/complete")) {
      return Response.json({
        id: "lesson",
        recipe: "item_walk",
        revision: 2,
        messages: [{ id: "m1", role: "assistant", content: "Choose the option that fits best." }],
        items: { open_check: { id: "chk_1", question: modelObject.quick_check.question, options: modelObject.quick_check.options } },
      });
    }
    return Response.json({});
  });
  const response = await POST(
    new Request("http://harness.local/api/kc/tutor/answer", {
      method: "POST",
      headers: { Accept: "text/event-stream" },
      body: JSON.stringify({ sessionId: "lesson", answer: "Quiz me", model, turnId: "g1", revision: 0, stream: true }),
    }),
  );
  assert.equal(response.status, 200);
  assert.match(response.headers.get("content-type") || "", /text\/event-stream/);
  const text = await response.text();
  const replyAt = text.indexOf("event: reply");
  const sessionAt = text.indexOf("event: session");
  assert.ok(replyAt >= 0 && sessionAt > replyAt);
  assert.match(text, /Choose the option that fits best/);
  assert.equal(text.includes("The conditioned stimulus is the answer."), false);
  assert.equal(text.includes("answer_text"), false);
});

test("a walkthrough drop is left for the API and does not retry the model", async (t) => {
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
  let modelCalls = 0;
  const retryBodies: string[] = [];
  const posts: { path: string; body: Record<string, unknown> }[] = [];
  t.mock.method(globalThis, "fetch", async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = new URL(input instanceof Request ? input.url : String(input));
    if (url.hostname === "openrouter.ai") {
      modelCalls += 1;
      if (modelCalls === 2) retryBodies.push(String(init?.body ?? ""));
      const payload = init?.body ? (JSON.parse(String(init.body)) as { stream?: boolean }) : {};
      return openRouterReply(model, firstObject, Boolean(payload.stream));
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
    if (url.pathname.endsWith("/turn/complete")) {
      return Response.json({
        id: "lesson",
        recipe: "item_walk",
        revision: 2,
        messages: [{ id: "m1", role: "assistant", content: "The bell becomes a signal after pairing." }],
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
  assert.equal(modelCalls, 1);
  assert.equal(retryBodies.length, 0);
  assert.equal(posts.some((item) => item.path.endsWith("/quick-check/preview")), false);
  const decision = posts.find((item) => item.path.endsWith("/turn/complete"));
  assert.deepEqual(decision?.body.item_decision, firstObject);
});

test("a streamed walkthrough reply waits for preview and hides a missing card", async (t) => {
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
  const modelObject = {
    reply: "The bell becomes a signal after pairing. Try the card.",
    safety_flag: "none",
    quick_check: droppedCheck,
    seen: { goals: [], help_requested: false, question_asked: false, wonder: "", off_course: false, affect: "engaged", skill_signals: [], profile_signals: [] },
  };
  const rewritten = "The bell becomes a signal after pairing.";
  t.mock.method(globalThis, "fetch", async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = new URL(input instanceof Request ? input.url : String(input));
    if (url.hostname === "openrouter.ai") {
      const payload = init?.body ? (JSON.parse(String(init.body)) as { stream?: boolean }) : {};
      return openRouterReply(model, modelObject, Boolean(payload.stream));
    }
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
      return Response.json({ kept: false, reason: "intent_deeper", question: droppedCheck.question, reply: rewritten });
    }
    if (url.pathname.endsWith("/lesson")) {
      return Response.json({ id: "lesson", recipe: "item_walk", revision: 0, tutor_model: model, messages: [] });
    }
    if (url.pathname.endsWith("/turn/complete")) {
      return Response.json({
        id: "lesson",
        recipe: "item_walk",
        revision: 2,
        messages: [{ id: "m1", role: "assistant", content: rewritten }],
        items: {},
      });
    }
    return Response.json({});
  });
  const response = await POST(
    new Request("http://harness.local/api/kc/tutor/answer", {
      method: "POST",
      headers: { Accept: "text/event-stream" },
      body: JSON.stringify({
        sessionId: "lesson",
        answer: "Help me get deeper on the bell.",
        model,
        turnId: "walk-stream",
        revision: 0,
        intent: "deeper",
        stream: true,
      }),
    }),
  );
  assert.equal(response.status, 200);
  const text = await response.text();
  const replyAt = text.indexOf("event: reply");
  const sessionAt = text.indexOf("event: session");
  assert.ok(replyAt >= 0 && sessionAt > replyAt);
  assert.match(text, /The bell becomes a signal after pairing/);
  assert.equal(text.includes("Try the card"), false);
});
