import assert from "node:assert/strict";
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

const root = fileURLToPath(new URL("..", import.meta.url));

function filesUnder(dir: string): string[] {
  const found: string[] = [];
  for (const name of readdirSync(dir)) {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) found.push(...filesUnder(path));
    else found.push(path);
  }
  return found;
}

test("Course settings Advanced saves the steering route", () => {
  const source = readFileSync(join(root, "components/KcIntakeForm.tsx"), "utf8");
  assert.match(source, /\/kc\/courses\/\$\{course\.id\}\/steering/);
  assert.match(source, /Steering mode/);
  assert.match(source, /Advanced/);
});

test("child and parent pages do not name the steering mode", () => {
  for (const folder of ["app/learn", "app/learn-mobile", "app/parent"]) {
    for (const path of filesUnder(join(root, folder))) {
      const text = readFileSync(path, "utf8");
      assert.equal(text.includes("steering_mode"), false, path);
    }
  }
});
