import assert from "node:assert/strict";
import { test } from "node:test";

import type { MapData, Tile } from "../src/events.ts";
import { floorNames } from "../src/floors.ts";

/** A map with a tile on every level up to the highest. */
function mapUpTo(top: number): MapData {
  const tiles = Array.from({ length: top + 1 }, (_value, level): Tile => [
    0,
    0,
    level,
    ".",
    0,
    0,
    0,
  ]);
  return {
    name: "Test",
    width: 1,
    height: 1,
    terrain: [],
    tiles,
    obstacles: [],
    links: [],
    structures: [],
  };
}

void test("Every level of a map has a name, and the highest one is the roof", () => {
  assert.deepEqual(floorNames(mapUpTo(0)), ["Ground"]);
  assert.deepEqual(floorNames(mapUpTo(1)), ["Ground", "Roof"]);
  assert.deepEqual(floorNames(mapUpTo(4)), [
    "Ground",
    "1st floor",
    "2nd floor",
    "3rd floor",
    "Roof",
  ]);
});
