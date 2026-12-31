import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

import {
  creatorPageHref,
  creatorRoot,
  creatorSurfaceOf,
  studioHref,
  studioRoot,
} from "./kc-creator-surface.ts";

test("mobile creator routes stay beside the desktop creator", () => {
  assert.equal(studioRoot("desktop"), "/kc-studio");
  assert.equal(studioRoot("mobile"), "/kc-studio-mobile");
  assert.equal(creatorRoot("desktop"), "/kc-creator");
  assert.equal(creatorRoot("mobile"), "/kc-creator-mobile");
  assert.equal(studioHref("mobile", { course: "abc", mode: "chat" }), "/kc-studio-mobile?course=abc&mode=chat");
  assert.equal(creatorPageHref("mobile", { course: "abc", kc: "n1" }), "/kc-creator-mobile?course=abc&kc=n1");
  assert.equal(creatorSurfaceOf("mobile"), "mobile");
  assert.equal(creatorSurfaceOf(""), "desktop");
});

test("phone creator keeps the same actions and uses a menu, overlays, and accordions", () => {
  const studio = readFileSync(new URL("../components/KcStudio.tsx", import.meta.url), "utf8");
  const chrome = readFileSync(new URL("../components/KcMobileCreatorChrome.tsx", import.meta.url), "utf8");
  const menu = readFileSync(new URL("./menu-pages.ts", import.meta.url), "utf8");
  const actions = readFileSync(new URL("./kc-actions.ts", import.meta.url), "utf8");
  const css = readFileSync(new URL("../app/globals.css", import.meta.url), "utf8");
  assert.match(menu, /Mobile course creator/);
  assert.match(menu, /\/kc-studio-mobile/);
  assert.match(studio, /surface/);
  assert.match(studio, /KcMobileCreatorChrome/);
  assert.match(studio, /kc-studio-bar/);
  assert.match(studio, /KcCourseSettings/);
  assert.match(studio, /KcStructureList/);
  assert.match(studio, /KcPipelinePanel/);
  assert.match(studio, /KcCourseChat/);
  assert.match(studio, /KcMobileCreatorChrome/);
  assert.match(chrome, /aria-label="Menu"/);
  assert.match(chrome, /kc-mobile-overlay/);
  assert.match(studio, /Courses/);
  assert.match(studio, /Outline/);
  assert.match(studio, /Work/);
  assert.match(studio, /AI/);
  assert.doesNotMatch(chrome, /Manage KC courses/);
  assert.match(studio, /KcMobileCreatorRemember/);
  assert.match(actions, /surfaceFromForm/);
  assert.match(css, /\.kc-mobile-creator/);
  assert.match(css, /\.kc-mobile-acc/);
  assert.match(css, /\.kc-mobile-acc-arrow/);
  assert.match(css, /\.kc-mobile-progress/);
  assert.match(css, /\.kc-mobile-overlay/);
});
