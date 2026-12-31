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

function openRouterReply(model: string, payload: unknown) {
  return Response.json({
    id: "offline",
    model,
    created: 1,
    choices: [{ index: 0, finish_reason: "stop", message: { role: "assistant", content: JSON.stringify(payload) } }],
    usage: { prompt_tokens: 11, completion_tokens: 4, total_tokens: 15 },
  });
}

test("a later tutor call sends prior lesson lines and completes score and logs together", async (t) => {
  const oldKey = process.env.OPENROUTER_API_KEY;
  t.after(() => {
    if (oldKey === undefined) delete process.env.OPENROUTER_API_KEY;
    else process.env.OPENROUTER_API_KEY = oldKey;
  });
  process.env.OPENROUTER_API_KEY = "offline-fixture";
  const model = "~deepseek/deepseek-flash-latest";
  const modelObject = {
    reply: "The food is the unconditioned stimulus.",
    safety_flag: "none",
    seen: { goals: [], help_requested: false, question_asked: false, wonder: "", off_course: false, affect: "engaged", skill_signals: [], profile_signals: [] },
  };
  let modelBody = "";
  const posts: { path: string; body: Record<string, unknown> }[] = [];
  t.mock.method(globalThis, "fetch", async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = new URL(input instanceof Request ? input.url : String(input));
    if (url.hostname === "openrouter.ai") {
      modelBody = String(init?.body ?? "");
      return openRouterReply(model, modelObject);
    }
    const body = init?.body ? (JSON.parse(String(init.body)) as Record<string, unknown>) : {};
    posts.push({ path: url.pathname, body });
    if (url.pathname.endsWith("/turn")) {
      return Response.json({
        id: "lesson",
        recipe: "item_walk",
        revision: 2,
        tutor_model: model,
        messages: [],
        system_prompt: "Teach the goals.\n\nThis turn\nAsk one question.\nLesson conversation so far.\nTutor: Hello. What do you already think?\nChild: I think the bell makes the dog hungry.",
        response_schema: { type: "object" },
        temperature: 0.4,
        user_message: "The food makes the dog salivate.",
        lesson_messages: [
          { role: "assistant", content: "Hello. What do you already think?" },
          { role: "user", content: "I think the bell makes the dog hungry." },
          { role: "assistant", content: "The bell starts as a signal that meant nothing." },
        ],
      });
    }
    if (url.pathname.endsWith("/lesson")) {
      return Response.json({ id: "lesson", recipe: "item_walk", revision: 1, tutor_model: model, messages: [] });
    }
    if (url.pathname.endsWith("/turn/complete")) {
      return Response.json({
        id: "lesson",
        recipe: "item_walk",
        revision: 3,
        messages: [{ id: "m1", role: "assistant", content: modelObject.reply }],
      });
    }
    return Response.json({});
  });

  const response = await POST(
    new Request("http://harness.local/api/kc/tutor/answer", {
      method: "POST",
      body: JSON.stringify({
        sessionId: "lesson",
        answer: "The food makes the dog salivate.",
        model,
        turnId: "g2",
        revision: 1,
      }),
    }),
  );
  assert.equal(response.status, 200, await response.clone().text());
  assert.match(modelBody, /Hello\. What do you already think\?/);
  assert.match(modelBody, /I think the bell makes the dog hungry\./);
  assert.match(modelBody, /The bell starts as a signal that meant nothing\./);
  assert.match(modelBody, /The food makes the dog salivate\./);
  const complete = posts.find((item) => item.path.endsWith("/turn/complete"));
  assert.ok(complete);
  assert.equal(complete?.body.model, model);
  assert.equal(posts.some((item) => item.path.endsWith("/decision")), false);
  assert.equal(posts.some((item) => item.path.endsWith("/model-prompts")), false);
  assert.equal(posts.some((item) => item.path.endsWith("/token-usage")), false);
});
