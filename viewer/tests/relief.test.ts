import assert from "node:assert/strict";
import { test } from "node:test";

import type { MapData, Tile } from "../src/events.ts";
import { describeHeight, heightOf, stepsOn } from "../src/relief.ts";

/**
 * From west to east: a ditch, level ground, a slope up to the east, a hilltop, and a cliff down to
 * level ground
 */
const HILL: MapData = {
  name: "Hill",
  width: 5,
  height: 1,
  terrain: [],
  tiles: [
    [0, 0, 0, ".", -4, 0, 0],
    [1, 0, 0, ".", 0, 0, 0],
    [2, 0, 0, ".", 0, 1, 8],
    [3, 0, 0, ".", 8, 0, 0],
    [4, 0, 0, ".", 0, 0, 0],
  ],
  obstacles: [],
  links: [],
  structures: [],
};

void test("Pointing at a tile says how high it is when that is not 0", () => {
  assert.equal(describeHeight(HILL, [0, 0, 0]), "Height −4");
  assert.equal(describeHeight(HILL, [1, 0, 0]), "");
  assert.equal(describeHeight(HILL, [2, 0, 0]), "Height 4, slopes up to the east");
  assert.equal(describeHeight(HILL, [3, 0, 0]), "Height 8");
  assert.equal(describeHeight(HILL, [9, 0, 0]), "");
  assert.equal(heightOf(HILL, [2, 0, 0]), 4);
});

void test("A line shows where the height changes, but not along a slope", () => {
  assert.deepEqual(stepsOn(HILL, 0), [
    { axis: 0, rise: 4, tile: [1, 0, 0] },
    { axis: 0, rise: -8, tile: [4, 0, 0] },
  ]);
  assert.deepEqual(stepsOn(HILL, 1), []);
});

void test("A steep side of a slope counts with the height of its middle", () => {
  const south = [0, 0, 0, 8, 0].map((height, x): Tile => [x, 1, 0, ".", height, 0, 0]);
  const wide = { ...HILL, height: 2, tiles: [...HILL.tiles, ...south] };
  assert.deepEqual(
    stepsOn(wide, 0).find(({ axis, tile }) => axis === 1 && tile[0] === 2),
    { axis: 1, rise: -4, tile: [2, 1, 0] },
  );
});
