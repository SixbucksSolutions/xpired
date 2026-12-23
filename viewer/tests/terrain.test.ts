import assert from "node:assert/strict";
import { test } from "node:test";

import type { MapData, ObstacleData } from "../src/events.ts";
import type { BattleState } from "../src/state.ts";
import { gapsBetween, nameOf } from "../src/terrain.ts";
import { RULES } from "./rules.ts";

const CRATE: ObstacleData = {
  id: 1,
  kind: "crate",
  height: 8,
  crossable: false,
  cover: 40,
  hp: 4,
  toughness: 0,
  glass: false,
  starts_open: null,
  swings_into: null,
  tiles: [[2, 3, 0]],
  edge: null,
};

const MAP: MapData = {
  name: "Test",
  width: 0,
  height: 0,
  terrain: [],
  tiles: [],
  obstacles: [],
  links: [],
  structures: [],
};

function stateWith(...obstacles: readonly ObstacleData[]): BattleState {
  const nothing = {
    explored: new Set<number>(),
    lastSeen: new Map(),
    spotted: new Set<number>(),
    tiles: new Set<number>(),
  };
  return {
    acting: null,
    map: MAP,
    obstacles: new Map(obstacles.map((data) => [data.id, { data, hp: data.hp, isOpen: false }])),
    rules: RULES,
    side: "soldiers",
    sight: { aliens: nothing, soldiers: nothing },
    turn: 1,
    units: new Map(),
    weakened: new Map(),
  };
}

void test("Pointing at something says how well it protects and what breaks it", () => {
  const wall = {
    ...CRATE,
    id: 2,
    kind: "wall",
    toughness: 1,
    tiles: [],
    edge: [2, 3, 0, 0],
  } as const;
  const boulder = { ...CRATE, id: 3, kind: "boulder", cover: 20, hp: 0, toughness: 2 } as const;
  const state = stateWith(CRATE, wall, { ...boulder, tiles: [[5, 5, 0]] });
  assert.equal(nameOf(state, [2.5, 3.5], 0), "Crate, high cover, anything can break it");
  assert.equal(nameOf(state, [2.1, 3.5], 0), "Wall, high cover, only explosions can break it");
  assert.equal(nameOf(state, [1.9, 3.5], 0), "Wall, high cover, only explosions can break it");
  assert.equal(nameOf(state, [5.5, 5.5], 0), "Boulder, low cover, nothing can break it");
  assert.equal(nameOf(state, [1.5, 3.5], 0), "");
  const fence = { ...wall, kind: "wire fence", height: 0, cover: 10, toughness: 0 };
  assert.equal(
    nameOf(stateWith(fence), [2, 3.5], 0),
    "Wire fence, poor cover, anything can break it",
  );
  const glass = { ...fence, kind: "glass wall", cover: 0, glass: true };
  assert.equal(
    nameOf(stateWith(glass), [2, 3.5], 0),
    "Glass wall, no cover, any shot through it breaks it",
  );
  // What counts as high cover belongs to the rules of the battle.
  const strict = { ...state, rules: { ...RULES, high_cover: 50 } };
  assert.equal(nameOf(strict, [2.5, 3.5], 0), "Crate, low cover, anything can break it");
  assert.equal(nameOf(state, [2.1, 4.5], 0), "");
  assert.equal(nameOf(state, [2.5, 3.5], 1), "");
});

void test("Something on several tiles has one name and one shape without gaps", () => {
  const bus: ObstacleData = {
    ...CRATE,
    kind: "bus",
    tiles: [
      [1, 1, 0],
      [2, 1, 0],
      [1, 2, 0],
    ],
  };
  const state = stateWith(bus);
  for (const [x, y] of bus.tiles) {
    assert.match(nameOf(state, [x + 0.5, y + 0.5], 0), /^Bus/u);
  }
  assert.equal(nameOf(state, [2.5, 2.5], 0), "");
});

void test("Something on several tiles is drawn without gaps between them", () => {
  const corner = [
    [1, 1, 0],
    [2, 1, 0],
    [1, 2, 0],
  ] as const;
  assert.deepEqual(gapsBetween(corner, 20), [
    [45, 35, 30, 20],
    [35, 45, 20, 30],
  ]);
  // Four tiles in a square also have a gap in the middle.
  const square = gapsBetween([...corner, [2, 2, 0]], 20);
  assert.equal(square.length, 5);
  assert.deepEqual(square[2], [45, 45, 30, 30]);
  assert.deepEqual(gapsBetween([[1, 1, 0]], 20), []);
});
