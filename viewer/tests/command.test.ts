import assert from "node:assert/strict";
import { test } from "node:test";

import {
  heldDoors,
  nextUnit,
  orderAt,
  pathTo,
  readyUnit,
  sideOf,
  simpleOrder,
} from "../src/command.ts";
import type {
  Edge,
  ObstacleData,
  Position,
  UnitChoices,
  UnitSetup,
  Weapon,
} from "../src/events.ts";
import type { BattleState, Obstacle } from "../src/state.ts";
import { RULES } from "./rules.ts";

const HOME: Position = [0, 0, 0];

const RIFLE: Weapon = {
  name: "Rifle",
  aim: 0,
  near: 5,
  far: 0,
  damage_low: 2,
  damage_high: 4,
  critical: 10,
  clip: 4,
  actions: 1,
  reach: 0,
  cover_damage: 3,
  tears: false,
};

function choicesFor(unit: number, actions = 2): UnitChoices {
  return {
    unit,
    actions,
    ammo: 4,
    grenades: [
      { name: "frag grenade", reach: 7, blast: 4, damage: 3, wall_blast: 2, wall_damage: 8 },
    ],
    steps: [
      { before: HOME, cost: 2, cover: [0, 0, 0, 0], to: [1, 0, 0] },
      { before: [1, 0, 0], cost: 4, cover: [40, 0, 0, 0], to: [2, 0, 0] },
      { before: [2, 0, 0], cost: 8, cover: [0, 0, 0, 0], to: [2, 0, 1] },
    ],
    shots: [{ chance: 65, cover: 20, critical: 10, flanked: false, target: 5 }],
    throws: [[5, 0, 0]],
    overwatch: true,
    reload: false,
    doors: [],
  };
}

function unitAt(id: number, position: Position): BattleState["units"] {
  const setup: UnitSetup = {
    id,
    name: "Lurker",
    side: "aliens",
    position,
    hp: 4,
    aim: 65,
    sight: 11,
    speed: 14,
    weapon: RIFLE,
    grenades: [],
  };
  return new Map([[id, { hp: 4, overwatch: false, position, setup }]]);
}

const state: BattleState = {
  acting: null,
  map: {
    name: "Test",
    width: 0,
    height: 0,
    terrain: [],
    tiles: [],
    obstacles: [],
    links: [],
    structures: [],
  },
  obstacles: new Map(),
  rules: RULES,
  side: "soldiers",
  sight: {
    aliens: { explored: new Set(), lastSeen: new Map(), spotted: new Set(), tiles: new Set() },
    soldiers: { explored: new Set(), lastSeen: new Map(), spotted: new Set([5]), tiles: new Set() },
  },
  turn: 1,
  units: unitAt(5, [5, 0, 1]),
  weakened: new Map(),
};

void test("A path lists every step in order, across floors", () => {
  assert.deepEqual(pathTo(choicesFor(1), [2, 0, 1]), [
    [1, 0, 0],
    [2, 0, 0],
    [2, 0, 1],
  ]);
  assert.deepEqual(pathTo(choicesFor(1), [9, 9, 0]), []);
});

void test("A click moves, shoots or does nothing, depending on the tile", () => {
  const choices = choicesFor(1);
  assert.deepEqual(orderAt(choices, state, [1, 0, 0], false), {
    path: [[1, 0, 0]],
    type: "move",
    unit: 1,
  });
  // The enemy is on the roof, but clicking on it from the ground floor still counts.
  assert.deepEqual(orderAt(choices, state, [5, 0, 0], false), {
    target: 5,
    type: "shoot",
    unit: 1,
  });
  assert.equal(orderAt(choices, state, [9, 9, 0], false), null);
});

void test("While throwing, a click only ever throws", () => {
  const choices = choicesFor(1);
  assert.deepEqual(orderAt(choices, state, [5, 0, 0], true), {
    at: [5, 0, 0],
    type: "throw_grenade",
    unit: 1,
  });
  assert.equal(orderAt(choices, state, [1, 0, 0], true), null);
});

void test("An order without a target is only given when it is allowed", () => {
  const choices = choicesFor(1);
  assert.deepEqual(simpleOrder(choices, "overwatch"), { type: "overwatch", unit: 1 });
  assert.equal(simpleOrder(choices, "reload"), null);
  assert.equal(simpleOrder(choices, "use_door"), null);
  assert.deepEqual(simpleOrder({ ...choices, doors: [7, 8] }, "use_door"), {
    door: 7,
    type: "use_door",
    unit: 1,
  });
});

void test("A door is named by the side of the tile it is on", () => {
  const edges = [
    [4, 5, 0, 1],
    [5, 5, 0, 0],
    [4, 6, 0, 1],
    [4, 5, 0, 0],
  ] as const;
  assert.deepEqual(
    edges.map((edge) => sideOf([4, 5, 0], edge)),
    ["north", "east", "south", "west"],
  );
});

function doorAt(id: number, edge: Edge): readonly [number, Obstacle] {
  const data: ObstacleData = {
    id,
    kind: "wooden door",
    height: 8,
    crossable: true,
    cover: 40,
    hp: 4,
    toughness: 0,
    glass: false,
    starts_open: false,
    swings_into: [4, 5, 0],
    tiles: [],
    edge,
  };
  return [id, { data, hp: 4, isOpen: false }];
}

void test("A door beside a unit that is not a choice is held", () => {
  const obstacles = new Map([
    doorAt(1, [4, 5, 0, 1]),
    doorAt(2, [5, 5, 0, 0]),
    doorAt(3, [4, 6, 0, 1]),
    doorAt(4, [6, 5, 0, 0]),
    doorAt(5, [4, 5, 1, 0]),
  ]);
  const held = heldDoors({ obstacles }, [4, 5, 0], [2]);
  assert.deepEqual(
    held.map(({ data }) => data.id),
    [1, 3],
  );
});

void test("The next unit is the next one that can act", () => {
  const squad = [choicesFor(1, 0), choicesFor(2), choicesFor(3, 0), choicesFor(4)];
  assert.equal(nextUnit(squad, null), 2);
  assert.equal(nextUnit(squad, 2), 4);
  assert.equal(nextUnit(squad, 4), 2);
  assert.equal(nextUnit([choicesFor(1, 0)], 1), null);
});

void test("The selected unit stays selected as long as it can act", () => {
  const squad = [choicesFor(1, 0), choicesFor(2), choicesFor(4)];
  assert.equal(readyUnit(squad, 4), 4);
  assert.equal(readyUnit(squad, 1), 2);
  assert.equal(readyUnit(squad, null), 2);
  assert.equal(readyUnit([choicesFor(1, 0), choicesFor(2, 0)], 2), 1);
  assert.equal(readyUnit([], 2), null);
});

void test("Of two enemies one above the other, a click picks the one on that floor", () => {
  const choices = choicesFor(1);
  const [shot] = choices.shots;
  assert.ok(shot);
  const both = { ...choices, shots: [shot, { ...shot, target: 6 }] };
  const units = new Map([...unitAt(5, [5, 0, 1]), ...unitAt(6, [5, 0, 0])]);
  const targets = [0, 1, 2].map((level) => {
    const order = orderAt(both, { ...state, units }, [5, 0, level], false);
    return order?.type === "shoot" ? order.target : null;
  });
  assert.deepEqual(targets, [6, 5, 5]);
});
