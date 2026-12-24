import assert from "node:assert/strict";
import { test } from "node:test";

import { contoursOn, spotHeights } from "../src/contours.ts";
import type { MapData, Tile } from "../src/events.ts";

/**
 * From west to east: level ground, a slope up to the east, a hilltop, a drop to level ground,
 * and a ditch
 */
const HILL: MapData = {
  name: "Hill",
  width: 5,
  height: 1,
  terrain: [],
  tiles: [
    [0, 0, 0, ".", 0, 0, 0],
    [1, 0, 0, ".", 0, 1, 4],
    [2, 0, 0, ".", 4, 0, 0],
    [3, 0, 0, ".", 0, 0, 0],
    [4, 0, 0, ".", -4, 0, 0],
  ],
  obstacles: [],
  links: [],
  structures: [],
};

function levelRow(y: number, height: number): readonly Tile[] {
  return [0, 1, 2, 3, 4].map((x) => [x, y, 0, ".", height, 0, 0]);
}

void test("A slope is crossed by evenly spaced lines, which meet along a cliff", () => {
  assert.deepEqual(contoursOn(HILL, 0), [
    { from: [1.25, 0], height: 1, to: [1.25, 1] },
    { from: [1.75, 0], height: 3, to: [1.75, 1] },
    { from: [3, 0], height: 1, to: [3, 1] },
    { from: [3, 0], height: 3, to: [3, 1] },
    { from: [4, 0], height: -3, to: [4, 1] },
    { from: [4, 0], height: -1, to: [4, 1] },
  ]);
});

void test("Lines turn the corner where the side of a slope drops off", () => {
  const wide = { ...HILL, height: 2, tiles: [...HILL.tiles, ...levelRow(1, 0)] };
  const side = contoursOn(wide, 0).filter(({ from, to }) => from[1] === 1 && to[1] === 1);
  assert.deepEqual(
    side.filter(({ from }) => from[0] < 2),
    [
      { from: [1.25, 1], height: 1, to: [2, 1] },
      { from: [1.75, 1], height: 3, to: [2, 1] },
    ],
  );
});

void test("Every level area away from height 0 has its height written once", () => {
  assert.deepEqual(spotHeights(HILL, 0), [
    { height: 4, tile: [2, 0, 0] },
    { height: -4, tile: [4, 0, 0] },
  ]);
  const plateau = { ...HILL, tiles: levelRow(0, 4) };
  assert.deepEqual(spotHeights(plateau, 0), [{ height: 4, tile: [2, 0, 0] }]);
});
