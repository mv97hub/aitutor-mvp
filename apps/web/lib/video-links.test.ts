import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

import { cleanVideoLinks, videoLinkLabel, videoLinkProblem, videoLinksFrom } from "./video-links.ts";

const webRoot = join(dirname(fileURLToPath(import.meta.url)), "..");

test("video links keep http(s) URLs and reject unsafe schemes", () => {
  assert.deepEqual(videoLinksFrom([" https://youtu.be/abc ", "", "https://youtu.be/abc"]), [
    "https://youtu.be/abc",
  ]);
  assert.equal(videoLinkProblem("https://www.youtube.com/watch?v=dQw4w9WgXcQ"), null);
  assert.equal(videoLinkProblem("http://example.com/clip.mp4"), null);
  assert.match(videoLinkProblem("javascript:alert(1)") ?? "", /http/);
  assert.match(videoLinkProblem("data:text/html,hi") ?? "", /http/);
  assert.deepEqual(cleanVideoLinks(["https://vimeo.com/1", "  "]).links, ["https://vimeo.com/1"]);
  assert.equal(cleanVideoLinks(["javascript:alert(1)"]).problem?.includes("http"), true);
  assert.equal(videoLinkLabel("https://youtu.be/abc"), "YouTube");
  assert.equal(videoLinkLabel("https://vimeo.com/1"), "vimeo.com");
});

test("the studio edits optional component video links and Topic Goals opens them in a new window", () => {
  const editor = readFileSync(join(webRoot, "components/KcGoalsEditor.tsx"), "utf8");
  const lesson = readFileSync(join(webRoot, "components/learn/items/ItemLesson.tsx"), "utf8");
  const panel = readFileSync(join(webRoot, "components/learn/items/GoalsPanel.tsx"), "utf8");
  const rail = readFileSync(join(webRoot, "components/learn/items/GoalsSessionRail.tsx"), "utf8");
  const studio = readFileSync(join(webRoot, "components/KcStudio.tsx"), "utf8");
  const tutor = readFileSync(join(webRoot, "components/KcTutor.tsx"), "utf8");
  const mobile = readFileSync(join(webRoot, "components/learn/LearnMobileTutor.tsx"), "utf8");
  assert.match(studio, /KcGoalsEditor/);
  assert.match(editor, /Video links, optional/);
  assert.match(editor, /\/video-links/);
  assert.match(editor, /Save video links/);
  assert.doesNotMatch(lesson, /videoLinksFrom|il-video-links|video_links/);
  assert.match(panel, /videoLinksFrom\(videoLinks\)/);
  assert.match(panel, /target="_blank"/);
  assert.match(panel, /rel="noopener noreferrer"/);
  assert.doesNotMatch(panel, /<iframe/);
  assert.match(rail, /videoLinks=\{session\.video_links\}/);
  assert.match(tutor, /<GoalsSessionRail/);
  assert.match(mobile, /<GoalsSessionRail/);
  assert.match(tutor, /<ItemLesson/);
  assert.match(mobile, /<ItemLesson/);
});
