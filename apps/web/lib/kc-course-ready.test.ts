import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

import { detailFrom } from "./api.ts";

test("a course-ready rejection shows the gap text", () => {
  assert.equal(
    detailFrom({ detail: ["Angle sum: no truth", "Angle sum: no outline"] }, "fallback"),
    "Angle sum: no truth · Angle sum: no outline",
  );
  assert.equal(detailFrom({ detail: ["The course has no components."] }, "fallback"), "The course has no components.");
  assert.equal(detailFrom({ detail: [{ msg: "Field required", type: "missing" }] }, "fallback"), "Field required");
});

test("KC Course Creator banner has no AI Block Scope", () => {
  const studio = readFileSync(new URL("../components/KcStudio.tsx", import.meta.url), "utf8");
  const banner = studio.slice(studio.indexOf('className="kc-fast"'), studio.indexOf("</KcBanner>"));
  assert.doesNotMatch(banner, /KcBlockScope/);
  assert.match(banner, /CreatorDebugButton/);
});
