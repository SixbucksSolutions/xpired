import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import { BLOCKS, WALLS } from "../src/looks.ts";

void test("everything the engine can put on a map has its own look", () => {
  const source = readFileSync(new URL("../../src/xpired/drawing.py", import.meta.url), "utf8");
  const kinds = Array.from(source.matchAll(/Kind\("(?<kind>[^"]+)"/gu), (match) => match[1] ?? "");
  const plain = new Set(["wall", "stone wall", "parapet"]);
  const missing = kinds.filter((kind) => !plain.has(kind) && !BLOCKS.has(kind) && !WALLS.has(kind));
  assert.ok(kinds.length > 40);
  assert.deepEqual(missing, []);
});
