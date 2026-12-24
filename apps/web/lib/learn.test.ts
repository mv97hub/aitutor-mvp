import assert from "node:assert/strict";
import test from "node:test";

import {
  CHILD_STATUSES,
  GRADE_SHORT,
  blockStepDivider,
  childDraftError,
  isChoiceSelectionMessage,
  lessonStepDivider,
  lessonThreadEntries,
  childWriteBody,
  displayChildStatus,
  explorerFor,
  friendlyStrength,
  initials,
  learnCoursePath,
  starBurst,
  topicStars,
  blankChildDraft,
  childAvatarAfterIconClick,
  withChildAvatarUrl,
} from "./learn.ts";

test("explorer ranks follow the shared star thresholds", () => {
  assert.equal(explorerFor(0).explorer_rank, "Curious Spark");
  assert.equal(explorerFor(74).explorer_level, 1);
  assert.equal(explorerFor(75).explorer_rank, "Concept Builder");
  assert.equal(explorerFor(249).explorer_level, 2);
  assert.equal(explorerFor(250).explorer_rank, "Discovery Navigator");
  assert.equal(explorerFor(600).explorer_rank, "Grand Scholar");
  assert.equal(explorerFor(600).explorer_next, null);
  assert.equal(explorerFor(600).explorer_percent, 100);
  assert.equal(explorerFor(75).explorer_percent, 0);
});

test("child status labels never include the technical mastery word", () => {
  assert.equal(displayChildStatus("Mastered", "completed", "known"), "Mastered");
  assert.equal(displayChildStatus("Completed", "completed", "fragile"), "Completed");
  assert.equal(displayChildStatus("Fragile", "completed", "fragile"), "Completed");
  assert.equal(displayChildStatus(undefined, "in_progress", ""), "In Progress");
  assert.equal(displayChildStatus(undefined, "not_started", ""), "Up Next");
  for (const label of CHILD_STATUSES) {
    assert.equal(/fragile/i.test(label), false);
  }
});

test("a new learner write includes the avatar, the persona fields, and the tutor model", () => {
  const draft = blankChildDraft();
  draft.name = "Nova";
  draft.age = "9";
  draft.avatar_preset = "fox";
  draft.interest_tags = ["space_and_science", "video_games"];
  draft.interests = "rockets";
  const body = childWriteBody(draft, { includeName: true });
  assert.equal(body.display_name, "Nova");
  const profile = body.child_profile as {
    avatar_preset: string;
    interest_tags: string[];
    interests: string;
    tutor_model: string;
    speech_mode: string;
  };
  assert.equal(profile.avatar_preset, "fox");
  assert.deepEqual(profile.interest_tags, ["space_and_science", "video_games"]);
  assert.equal(profile.interests, "rockets");
  assert.equal(profile.tutor_model, "gpt-6-luna");
  assert.equal(body.tutor_model, "gpt-6-luna");
  assert.equal(profile.speech_mode, "two_way");
  assert.equal(body.speech_mode, "two_way");
  assert.equal(Object.keys(profile).length, 14);
});

test("topic stars and a passed block use the child star rules", () => {
  assert.equal(
    topicStars({
      status: "completed",
      mastery: "known",
      completed_blocks: 1,
      first_try_blocks_count: 1,
      revealed_blocks_count: 0,
    }),
    55,
  );
  assert.equal(
    topicStars({
      status: "completed",
      mastery: "fragile",
      completed_blocks: 1,
      first_try_blocks_count: 0,
      revealed_blocks_count: 1,
    }),
    35,
  );
  const first = starBurst([], [{ id: "a", status: "completed", outcome: "passed", attempts: 1 }]);
  assert.equal(first.award, 15);
  assert.equal(first.firstTry, true);
  const again = starBurst(first.seen, [{ id: "a", status: "completed", outcome: "passed", attempts: 1 }]);
  assert.equal(again.award, 0);
  assert.equal(friendlyStrength("A required block was revealed."), "You finished this topic.");
  assert.equal(learnCoursePath("stu", "course", { kc: "topic" }).includes("/kc-tutor"), false);
});

test("a step divider names the finished step and the one that is opening", () => {
  const blocks = [
    { index: 0, type_label: "Topic + Goal", short_title: "Rise of Julius Caesar" },
    { index: 1, type_label: "Worked example", short_title: "" },
    { index: 5, type_label: "Retrieval check", short_title: "Rise of Julius Caesar" },
  ];
  assert.equal(
    blockStepDivider(undefined, 0, blocks, 6),
    "Step 1 of 6 — Topic + Goal — Rise of Julius Caesar",
  );
  assert.equal(blockStepDivider(undefined, 2, blocks, 6), null);
  assert.equal(blockStepDivider(0, 0, blocks, 6), null);
  assert.equal(
    blockStepDivider(0, 1, blocks, 4),
    "Step 1 complete · Up next: Step 2 of 4 — Worked example",
  );
  assert.equal(
    blockStepDivider(4, 5, blocks, 6),
    "Step 5 complete · Up next: Step 6 of 6 — Retrieval check — Rise of Julius Caesar",
  );
  assert.equal(blockStepDivider(undefined, 0, [{ index: 0, type_label: "Topic + Goal" }], 6), "Step 1 of 6 — Topic + Goal");
});

test("a step chip is drawn once, after the reply that finished the step", () => {
  const blocks = [
    { index: 0, type_label: "Close reading", short_title: "Romeo" },
    { index: 1, type_label: "Multiple choice", short_title: "" },
    { index: 2, type_label: "Retrieval check", short_title: "" },
  ];
  const messages = [
    { role: "assistant", step: 0 },
    { role: "user", step: 1 },
    { role: "assistant", step: 0 },
    { role: "assistant", step: 1 },
    { role: "user", step: 2 },
    { role: "assistant", step: 1 },
    { role: "assistant", step: 2 },
  ];
  const chips = messages.map((_, index) => lessonStepDivider(messages, index, blocks, 3));
  assert.equal(chips[0], "Step 1 of 3 — Close reading — Romeo");
  assert.equal(chips[1], null);
  assert.equal(chips[2], null);
  assert.equal(chips[3], "Step 1 complete · Up next: Step 2 of 3 — Multiple choice");
  assert.equal(chips[4], null);
  assert.equal(chips[5], null);
  assert.equal(chips[6], "Step 2 complete · Up next: Step 3 of 3 — Retrieval check");
  const waiting = [
    { role: "assistant", step: 0 },
    { role: "user", step: 1 },
  ];
  assert.equal(lessonStepDivider(waiting, 1, blocks, 3), null);
  const saved = [
    { role: "assistant", step: 0 },
    { role: "user", step: 0 },
    { role: "assistant", step: 0 },
    { role: "assistant", step: 1 },
  ];
  assert.deepEqual(
    saved.map((_, index) => lessonStepDivider(saved, index, blocks, 3)),
    [chips[0], null, null, chips[3]],
  );
});

test("a selected choice stays on its card and is not a student bubble on the next step", () => {
  const selected = "Shakespeare was baptized in Stratford-upon-Avon in April 1564.";
  const other = "Shakespeare was born in London in 1616.";
  const stored = `${selected}\na. ${selected}\nb. ${other}`;
  const blocks = [
    { index: 0, type_label: "Multiple choice", short_title: "" },
    { index: 1, type_label: "Retrieval check", short_title: "" },
  ];
  const messages = [
    { id: "lead", role: "assistant", step: 0, content: "Here is a question." },
    { id: "pick", role: "user", step: 0, content: stored },
    { id: "reply", role: "assistant", step: 0, content: "That's right." },
    { id: "next", role: "assistant", step: 1, content: "What do you remember about the Globe?" },
  ];
  const held = [{
    anchorId: "lead",
    prompt: "Which is true?",
    choices: [
      { id: "a", text: selected },
      { id: "b", text: other },
    ],
    selectedIds: ["a"],
    note: "",
  }];
  assert.equal(isChoiceSelectionMessage(stored), true);
  assert.equal(isChoiceSelectionMessage("The Globe was a theatre."), false);
  assert.equal(isChoiceSelectionMessage("I think so.\nBecause the date matches."), false);

  const entries = lessonThreadEntries(messages, blocks, 2, held, selected, null);
  assert.deepEqual(
    entries.map((entry) => entry.kind === "chip" ? `chip:${entry.text}` : entry.kind === "bubble" ? `bubble:${entry.id}` : entry.kind === "choice" ? `choice:${entry.card.selectedIds.join(",")}` : `echo:${entry.content}`),
    [
      "chip:Step 1 of 2 — Multiple choice",
      "bubble:lead",
      "choice:a",
      "bubble:reply",
      "chip:Step 1 complete · Up next: Step 2 of 2 — Retrieval check",
      "bubble:next",
    ],
  );
  const choice = entries.find((entry) => entry.kind === "choice");
  assert.equal(choice?.kind === "choice" && choice.card.prompt, "Which is true?");
  assert.equal(choice?.kind === "choice" && choice.card.choices.find((item) => item.id === "a")?.text, selected);
  assert.equal(entries.some((entry) => entry.kind === "echo"), false);
  assert.equal(entries.some((entry) => entry.kind === "bubble" && entry.id === "pick"), false);

  const reloaded = lessonThreadEntries(messages, blocks, 2, [], selected, null);
  const rebuilt = reloaded.find((entry) => entry.kind === "choice");
  assert.equal(rebuilt?.kind === "choice" && rebuilt.card.anchorId, "lead");
  assert.equal(rebuilt?.kind === "choice" && rebuilt.live, false);
  assert.equal(rebuilt?.kind === "choice" && rebuilt.card.choices.find((item) => item.id === "a")?.text, selected);
  assert.equal(reloaded.some((entry) => entry.kind === "bubble" && entry.id === "pick"), false);
  assert.equal(reloaded.some((entry) => entry.kind === "echo"), false);
  assert.equal(
    reloaded.filter((entry) => entry.kind === "chip").map((entry) => entry.kind === "chip" ? entry.text : "").at(-1),
    "Step 1 complete · Up next: Step 2 of 2 — Retrieval check",
  );

  const typed = [
    { id: "ask", role: "assistant", step: 1, content: "What do you remember about the Globe?" },
    { id: "answer", role: "user", step: 1, content: "The Globe was a theatre." },
  ];
  const typedEntries = lessonThreadEntries(typed, blocks, 2, [], null, null);
  assert.deepEqual(
    typedEntries.map((entry) => (entry.kind === "bubble" ? entry.id : entry.kind)),
    ["ask", "answer"],
  );
  const waiting = lessonThreadEntries(typed.slice(0, 1), blocks, 2, [], "The Globe was a theatre.", null);
  assert.equal(waiting.some((entry) => entry.kind === "echo" && entry.content === "The Globe was a theatre."), true);

  const early = [
    messages[0],
    { id: "pick", role: "user", step: 1, content: stored },
    messages[2],
    messages[3],
  ];
  const earlyEntries = lessonThreadEntries(early, blocks, 2, [], null, null);
  assert.deepEqual(
    earlyEntries.map((entry) => entry.kind === "chip" ? "chip" : entry.kind === "bubble" ? entry.id : entry.kind),
    ["chip", "lead", "choice", "reply", "chip", "next"],
  );
  assert.deepEqual(
    early.map((_, index) => lessonStepDivider(early, index, blocks, 2)),
    [ "Step 1 of 2 — Multiple choice", null, null, "Step 1 complete · Up next: Step 2 of 2 — Retrieval check" ],
  );

  const open = lessonThreadEntries(messages.slice(0, 1), blocks, 2, [], null, {
    anchorId: "lead",
    prompt: "Which is true?",
    choices: held[0].choices,
  });
  const live = open.find((entry) => entry.kind === "choice");
  assert.equal(live?.kind === "choice" && live.live, true);
  assert.equal(open.some((entry) => entry.kind === "bubble" && entry.id !== "lead"), false);
});

test("an icon click keeps the chosen preset after the picker clears the image", () => {
  const start = blankChildDraft();
  start.avatar_url = "https://example.com/photo.png";
  const chosen = childAvatarAfterIconClick(start, "fox");
  assert.equal(chosen.avatar_preset, "fox");
  assert.equal(chosen.avatar_url, "");
  const staleUrlClear = withChildAvatarUrl(start, null);
  assert.equal(staleUrlClear.avatar_preset, "");
  const saved = childWriteBody({ ...chosen, name: "Nova", age: "9" }, { includeName: false });
  const profile = saved.child_profile as { avatar_preset: string; avatar_url: string };
  assert.equal(profile.avatar_preset, "fox");
  assert.equal(profile.avatar_url, "");

  const reset = childAvatarAfterIconClick(chosen, "default_circle");
  assert.equal(reset.avatar_preset, "");
  assert.equal(reset.avatar_url, "");
  const settings = childWriteBody({ ...reset, name: "Nova", age: "9" }, { includeName: false });
  const resetProfile = settings.child_profile as { avatar_preset: string; avatar_url: string };
  assert.equal(resetProfile.avatar_preset, "");
  assert.equal(resetProfile.avatar_url, "");
});

test("initials fall back when a child has not picked an icon", () => {
  assert.equal(initials("Storm"), "ST");
  assert.equal(initials("Iron Man"), "IM");
  assert.equal(initials("  "), "?");
});

test("adult learners (18+) are accepted up to age 120 with Adult grade label", () => {
  assert.equal(GRADE_SHORT.adult, "Adult (18+)");
  const adult = { ...blankChildDraft(), name: "Alex", age: "32" };
  assert.equal(childDraftError(adult), null);
  assert.equal(childDraftError({ ...adult, age: "120" }), null);
  assert.match(childDraftError({ ...adult, age: "121" }) ?? "", /4 to 120/);
});
