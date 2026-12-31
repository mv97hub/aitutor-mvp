import assert from "node:assert/strict";
import test from "node:test";

import {
  SAFE_STREAM_REPLY,
  encodeTutorEvent,
  publicTutorReply,
  replyReadyToShow,
  wantsTutorStream,
} from "./tutor-reply-stream.ts";

test("a streamed reply waits until a later field exists, then hides a check answer", () => {
  assert.equal(replyReadyToShow({ reply: "The bell is a signal." }).ready, false);
  const shown = replyReadyToShow({
    reply: "The conditioned stimulus is the right pick.",
    quick_check: {
      present: true,
      answer_text: "The conditioned stimulus",
      options: ["The conditioned stimulus", "Food", "A bell"],
      correct_index: 0,
    },
  });
  assert.equal(shown.ready, true);
  assert.equal(shown.text, SAFE_STREAM_REPLY);
  assert.equal(
    publicTutorReply("Choose the option that fits best.", {
      present: true,
      answer_text: "The conditioned stimulus",
    }),
    "Choose the option that fits best.",
  );
});

test("stream requests are detected from the body or Accept header", () => {
  assert.equal(wantsTutorStream(new Request("http://local", { method: "POST" }), { stream: true }), true);
  assert.equal(
    wantsTutorStream(new Request("http://local", { method: "POST", headers: { Accept: "text/event-stream" } })),
    true,
  );
  assert.equal(wantsTutorStream(new Request("http://local", { method: "POST" }), {}), false);
  assert.match(encodeTutorEvent({ event: "reply", text: "Hello" }), /event: reply/);
});
