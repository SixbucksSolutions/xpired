import assert from "node:assert/strict";
import { test } from "node:test";

import { contoursOn, spotHeights } from "../src/contours.ts";
import type { MapData } from "../src/events.ts";

/** Level ground, a slope up to the east, a hilltop beside a cliff and a ditch. */
const HILL: MapData = {
  name: "Hill",
  width: 5,
  height: 1,
  terrain: [],
  levels: [{ ground: ["....."], heights: [[0, 0, 4, 0, -4]] }],
  slopes: [[1, 0, 0, 1, 4]],
  obstacles: [],
  links: [],
  structures: [],
};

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
  const wide = {
    ...HILL,
    height: 2,
    levels: [
      {
        ground: [".....", "....."],
        heights: [
          [0, 0, 4, 0, -4],
          [0, 0, 0, 0, 0],
        ],
      },
    ],
  };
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
  const plateau = {
    ...HILL,
    levels: [{ ground: ["....."], heights: [[4, 4, 4, 4, 4]] }],
    slopes: [],
  };
  assert.deepEqual(spotHeights(plateau, 0), [{ height: 4, tile: [2, 0, 0] }]);
});
