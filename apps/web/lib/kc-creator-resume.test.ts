import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

import {
  MOBILE_CREATOR_RESUME_KEY,
  MOBILE_STUDIO_RESUME_KEY,
  creatorResumeFromQuery,
  parseCreatorResume,
  parseStudioResume,
  resumeCookie,
  resumeCreatorHref,
  resumeStudioHref,
  serializeResume,
  studioResumeFromQuery,
} from "./kc-creator-resume.ts";

test("mobile studio resume keeps the course, lesson, and chat mode", () => {
  const resume = studioResumeFromQuery({
    course: "course-1",
    kc: "lesson-2",
    mode: "chat",
    model: "gpt-6-luna",
  });
  assert.deepEqual(resume, {
    course: "course-1",
    kc: "lesson-2",
    mode: "chat",
    model: "gpt-6-luna",
  });
  assert.equal(
    resumeStudioHref(resume, ["course-1"]),
    "/kc-studio-mobile?course=course-1&kc=lesson-2&mode=chat&model=gpt-6-luna",
  );
  assert.equal(resumeStudioHref(resume, ["other"]), null);
  assert.equal(studioResumeFromQuery({}), null);
});

test("stored resume ignores junk and a missing course", () => {
  assert.equal(parseStudioResume("not-json"), null);
  assert.equal(parseStudioResume(JSON.stringify({ course: "../etc" })), null);
  assert.deepEqual(parseStudioResume(serializeResume({ course: "abc", mode: "chat" })), {
    course: "abc",
    mode: "chat",
  });
  assert.deepEqual(parseStudioResume(encodeURIComponent(serializeResume({ course: "abc" }))), {
    course: "abc",
  });
  assert.deepEqual(parseCreatorResume(JSON.stringify({ course: "abc", kc: "n1" })), {
    course: "abc",
    kc: "n1",
  });
  assert.equal(
    resumeCreatorHref(creatorResumeFromQuery({ course: "abc", kc: "n1" }), ["abc"]),
    "/kc-creator-mobile?course=abc&kc=n1",
  );
});

test("mobile creator pages restore the last course when opened with no query", () => {
  const studio = readFileSync(new URL("../app/kc-studio-mobile/page.tsx", import.meta.url), "utf8");
  const creator = readFileSync(new URL("../app/kc-creator-mobile/page.tsx", import.meta.url), "utf8");
  const studioUi = readFileSync(new URL("../components/KcStudio.tsx", import.meta.url), "utf8");
  const creatorUi = readFileSync(new URL("../components/KcCreator.tsx", import.meta.url), "utf8");
  assert.match(studio, /resumeStudioHref/);
  assert.match(studio, /MOBILE_STUDIO_RESUME_KEY/);
  assert.match(creator, /resumeCreatorHref/);
  assert.match(creator, /MOBILE_CREATOR_RESUME_KEY/);
  assert.match(studioUi, /KcMobileCreatorRemember/);
  assert.match(creatorUi, /KcMobileCreatorRemember/);
  assert.match(resumeCookie(MOBILE_STUDIO_RESUME_KEY, '{"course":"abc"}'), /kc-mobile-studio-resume=/);
  assert.equal(MOBILE_CREATOR_RESUME_KEY, "kc-mobile-creator-resume");
});
