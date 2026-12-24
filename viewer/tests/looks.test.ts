import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import type { MapData } from "../src/events.ts";
import { BLOCKS, GROUND, WALLS } from "../src/looks.ts";
import { terrainOf } from "../src/terrain.ts";

/**
 * The Python file that says what can be on a map. These tests search its text for every kind of
 * obstacle and ground, so nobody has to keep a second list here.
 */
const DRAWING = readFileSync(new URL("../../src/xpired/drawing.py", import.meta.url), "utf8");

void test("everything the engine can put on a map has its own look", () => {
  const kinds = Array.from(DRAWING.matchAll(/Kind\("(?<kind>[^"]+)"/gu), (match) => match[1] ?? "");
  // These have no look of their own on purpose. `drawWall` draws them as plain high or low walls.
  const plain = new Set(["wall", "stone wall", "parapet"]);
  const missing = kinds.filter((kind) => !plain.has(kind) && !BLOCKS.has(kind) && !WALLS.has(kind));
  assert.ok(kinds.length > 40);
  assert.deepEqual(missing, []);
});

void test("every kind of ground has its own color", () => {
  const names = Array.from(
    DRAWING.matchAll(/TerrainType\(letter=(?<name>\w+)/gu),
    (match) => match[1],
  );
  const letters = new Map(
    Array.from(DRAWING.matchAll(/^(?<name>\w+) = "(?<letter>.)"/gmu), (match) => [
      match[1],
      match[2],
    ]),
  );
  assert.ok(names.length > 10);
  assert.deepEqual(
    names.filter((name) => !GROUND.has(letters.get(name) ?? "")),
    [],
  );
});

void test("pointing at a tile names its terrain and what it does", () => {
  const map: MapData = {
    name: "Test",
    width: 4,
    height: 1,
    terrain: [
      { letter: ".", name: "grass", passable: true, cost: 0 },
      { letter: "~", name: "water", passable: false, cost: 0 },
      { letter: "%", name: "deep snow", passable: true, cost: 1 },
    ],
    tiles: [
      [0, 0, 0, ".", 0, 0, 0],
      [1, 0, 0, "~", 0, 0, 0],
      [2, 0, 0, "%", 0, 0, 0],
    ],
    obstacles: [],
    links: [],
    structures: [],
  };
  assert.deepEqual(
    [0, 1, 2, 3].map((x) => terrainOf(map, [x, 0, 0])),
    ["Grass", "Water, nobody can stand here", "Deep snow, slow to cross", ""],
  );
});
