import assert from "node:assert/strict";
import { test } from "node:test";

import type { MapData } from "../src/events.ts";
import { tileAt, tilesOn } from "../src/tiles.ts";

/** Two by two tiles of ground, one of which is missing, and a roof over one corner */
const MAP: MapData = {
  name: "Test",
  width: 2,
  height: 2,
  terrain: [],
  tiles: [
    [0, 0, 0, ".", 0, 0, 0],
    [1, 0, 0, ".", 0, 0, 0],
    [1, 1, 0, ".", 4, 0, 0],
    [0, 0, 1, "^", 8, 0, 0],
  ],
  obstacles: [],
  links: [],
  structures: [],
};

void test("A tile is found by its position, and only where there is one", () => {
  assert.equal(tileAt(MAP, [1, 1, 0]), MAP.tiles[2]);
  assert.equal(tileAt(MAP, [0, 0, 1]), MAP.tiles[3]);
  assert.equal(tileAt(MAP, [0, 1, 0]), undefined);
  // These four are outside the map. The last three have the same number as a tile that is there.
  assert.equal(tileAt(MAP, [2, 0, 1]), undefined);
  assert.equal(tileAt(MAP, [-1, 1, 0]), undefined);
  assert.equal(tileAt(MAP, [0, 2, 0]), undefined);
  assert.equal(tileAt(MAP, [1, -1, 1]), undefined);
});

void test("A level has only its own tiles", () => {
  assert.deepEqual(tilesOn(MAP, 1), [[0, 0, 1]]);
  assert.equal(tilesOn(MAP, 0).length, 3);
  assert.deepEqual(tilesOn(MAP, 2), []);
});
