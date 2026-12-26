import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import type { Event, ShotFired } from "../src/events.ts";
import { parseRecording } from "../src/recording.ts";
import { stateAfter } from "../src/state.ts";
import { describe } from "../src/words.ts";

const TEXT = readFileSync(new URL("battle.jsonl", import.meta.url), "utf8");
const recording = parseRecording(TEXT);
const [soldier] = recording.setup.units;
const alien = recording.setup.units.find(({ side }) => side === "aliens");
const [obstacle] = recording.setup.map.obstacles;
assert.ok(soldier && alien && obstacle);

const SHOT: ShotFired = {
  type: "shot_fired",
  unit: soldier.id,
  target: alien.id,
  start: soldier.position,
  end: alien.position,
  reaction: false,
  chance: 65,
  cover: 20,
  flanked: false,
  roll: 12,
  result: "hit",
};

void test("The log says what happened, to whom and who won", () => {
  const { side, id: unit, name } = soldier;
  const enemy = alien.name;
  const { id, kind } = obstacle;
  const setup = { ...alien, name: "Stranger" };
  const odds = "65% chance, rolled 12, low cover";
  const lines: readonly (readonly [Event, string, string])[] = [
    [{ type: "turn_started", turn: 3, side: "aliens" }, "Turn 3: Aliens", ""],
    [
      { type: "order_given", side, order: { type: "move", unit, path: [] }, why: "Closing in" },
      `${name} moves`,
      "Closing in",
    ],
    [
      { type: "order_given", side, order: { type: "reload", unit }, why: "" },
      `${name} reloads`,
      "",
    ],
    [{ type: "overwatch_set", unit }, `${name} goes on overwatch`, ""],
    [{ type: "unit_spotted", side, unit: alien.id }, `Soldiers spot ${enemy}`, ""],
    [
      { type: "enemy_sighted", side, unit: setup, hp: 1, overwatch: false },
      "Soldiers spot Stranger",
      "",
    ],
    [SHOT, `${name} fires at ${enemy} and hits`, odds],
    [
      { ...SHOT, chance: null, cover: null, flanked: null, roll: null },
      `${name} fires at ${enemy} and hits`,
      "",
    ],
    [{ ...SHOT, result: "critical" }, `${name} fires at ${enemy} and lands a critical hit`, odds],
    [{ ...SHOT, result: "cover" }, `${name} fires at ${enemy} and hits the cover`, odds],
    [
      { ...SHOT, reaction: true, result: "miss" },
      `${name} fires on overwatch at ${enemy} and misses`,
      odds,
    ],
    [
      { type: "grenade_exploded", unit, at: alien.position, tiles: [] },
      `${name} throws a grenade`,
      "",
    ],
    [
      { type: "unit_damaged", unit: alien.id, amount: 3, hp: 1 },
      `${enemy} loses 3 health`,
      "1 left",
    ],
    [{ type: "unit_killed", unit: alien.id, by: unit }, `${enemy} is dead`, `Killed by ${name}`],
    [{ type: "unit_killed", unit, by: 0 }, `${name} is dead`, "Killed by Something"],
    [
      { type: "obstacle_damaged", obstacle: id, amount: 2, hp: 0 },
      `${kind.charAt(0).toUpperCase()}${kind.slice(1)} destroyed`,
      "",
    ],
    [
      { type: "battle_ended", winner: "soldiers", reason: "eliminated", turn: 4 },
      "Soldiers win in turn 4",
      "",
    ],
    [
      { type: "battle_ended", winner: "aliens", reason: "eliminated", turn: 4 },
      "Aliens win in turn 4",
      "",
    ],
    [
      { type: "battle_ended", winner: null, reason: "eliminated", turn: 4 },
      "Nobody is left standing",
      "",
    ],
    [{ type: "battle_ended", winner: null, reason: "turn_limit", turn: 4 }, "Time ran out", ""],
  ];
  const state = stateAfter(recording, 1);
  assert.deepEqual(
    lines.map(([event]) => {
      const line = describe(state, event);
      return [line?.text, line?.detail];
    }),
    lines.map(([, text, detail]) => [text, detail]),
  );
  assert.equal(describe(state, { type: "obstacle_damaged", obstacle: id, amount: 2, hp: 1 }), null);
});
