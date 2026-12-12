import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

import {
  TESTER_FEEDBACK_BEFORE,
  TESTER_NOTE_LIMIT,
  placeTesterNotes,
  testerFeedbackChatPath,
  testerNoteFirstLine,
  testerNoteGroup,
  testerNotePreview,
} from "./tester-feedback.ts";

const webRoot = join(dirname(fileURLToPath(import.meta.url)), "..");

function source(path: string): string {
  return readFileSync(join(webRoot, path), "utf8");
}

test("a note sits on its message, falls back to the seq, or stays above the transcript", () => {
  const messages = [
    { id: "line-1", seq: 1 },
    { id: "line-2", seq: 2 },
  ];
  const onLine = { anchor_message_id: "line-2", anchor_seq: 2, created_at: "2026-12-12T16:00:00Z" };
  const bySeq = { anchor_message_id: "gone", anchor_seq: 1, created_at: "2026-12-12T16:01:00Z" };
  const before = { anchor_message_id: null, anchor_seq: null, created_at: "2026-12-12T15:00:00Z" };
  const removed = { anchor_message_id: null, anchor_seq: 9, created_at: "2026-12-12T16:02:00Z" };

  assert.equal(testerNoteGroup(onLine, messages), "line-2");
  assert.equal(testerNoteGroup(bySeq, messages), "line-1");
  assert.equal(testerNoteGroup(before, messages), TESTER_FEEDBACK_BEFORE);
  assert.equal(testerNoteGroup(removed, messages), TESTER_FEEDBACK_BEFORE);

  const placed = placeTesterNotes(messages, [onLine, bySeq, before, removed]);
  assert.deepEqual(placed.byMessageId.get("line-2"), [onLine]);
  assert.deepEqual(placed.byMessageId.get("line-1"), [bySeq]);
  assert.deepEqual(placed.before, [before, removed]);
  assert.equal(testerNoteFirstLine("First line\nSecond"), "First line");
  assert.equal(testerNotePreview("x".repeat(200)).length, 180);
  assert.equal(
    testerFeedbackChatPath("session-1", "note-1"),
    "/admin/kc-chats?session=session-1&feedback=note-1",
  );
  assert.equal(TESTER_NOTE_LIMIT, 2000);
});

test("feedback sits immediately left of Debug on every learn lesson", () => {
  const bar = source("components/learn/LearnQuestPanel.tsx");
  const tools = bar.slice(bar.indexOf('className="learn-course-tools"'), bar.indexOf("learn-tutor-chip"));
  const feedback = tools.indexOf("learn-feedback-toggle");
  const debug = tools.indexOf("learn-debug-toggle");
  const guidebook = tools.indexOf("Guidebook");
  assert.ok(feedback >= 0 && feedback < debug && debug < guidebook);

  const tutor = source("components/KcTutor.tsx");
  assert.match(tutor, /onFeedback=\{\(\) => setFeedbackOpen\(true\)\}/);
  assert.doesNotMatch(tutor, /is_test/);
  const dialog = source("components/learn/TesterFeedbackDialog.tsx");
  assert.match(dialog, /What feedback do you want to provide/);
  assert.match(dialog, /What would you suggest be changed to make the app better/);
  assert.match(dialog, /maxLength=\{TESTER_NOTE_LIMIT\}/);
  assert.match(dialog, /anchor_message_id/);
  assert.match(dialog, /reply_in_flight/);
  assert.doesNotMatch(dialog, /category|How much it got in the way|Your name|display_name/i);
  const lesson = source("components/learn/KcLesson.tsx");
  assert.match(lesson, /onReplyInFlight\?\.\(speaking \|\| answering \|\| showPendingLine \|\| session\.needs_speech\)/);
});

test("admin chat shows the note only in debug and the list opens that chat", () => {
  const view = source("components/KcSessionView.tsx");
  assert.match(view, /aria-label=\{label\}/);
  assert.match(view, /Tester feedback/);
  assert.match(view, /Feedback from before the first line/);
  assert.match(view, /debug\s*\?\s*placeTesterNotes|notePlacement = debug/);
  const parent = source("components/parent/ParentChats.tsx");
  assert.match(parent, /<SessionView session=\{session\} heading="work" \/>/);
  assert.doesNotMatch(parent, /focusFeedbackId|tester_notes/);

  const chats = source("components/ViewKcChats.tsx");
  assert.match(chats, /initialSessionId/);
  assert.match(chats, /initialFeedbackId/);
  assert.match(chats, /focusFeedbackId/);
  const page = source("app/admin/kc-chats/page.tsx");
  const home = source("app/admin/page.tsx");
  for (const file of [page, home]) {
    assert.match(file, /query\.session/);
    assert.match(file, /query\.feedback/);
  }

  const menu = source("components/admin/AdminMenu.tsx");
  const kc = menu.indexOf('label: "KC View Chats"');
  const feedback = menu.indexOf('label: "Tester feedback"');
  const config = menu.indexOf('label: "AI Tutor Configurations"');
  assert.ok(kc >= 0 && kc < feedback && feedback < config);
  assert.match(menu, /href: "\/admin\/tester-feedback"/);
  const list = source("components/admin/TesterFeedbackList.tsx");
  assert.match(list, /testerFeedbackChatPath/);
  assert.match(list, /Show test children/);
  assert.match(list, /useState\(true\)/);
  assert.doesNotMatch(list, /category/);
});
