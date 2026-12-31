import assert from "node:assert/strict";
import test from "node:test";

import { courseStatus } from "./kc-course-status.ts";

test("course status is Draft, Ready, or Disabled from ready and published_at", () => {
  assert.equal(courseStatus({ ready: false, published_at: null }), "Draft");
  assert.equal(courseStatus({ ready: true, published_at: "2026-12-01T00:00:00+00:00" }), "Ready");
  assert.equal(courseStatus({ ready: false, published_at: "2026-12-01T00:00:00+00:00" }), "Disabled");
  assert.equal(courseStatus({ ready: false }), "Draft");
});
