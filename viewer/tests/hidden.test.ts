import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import type { Perspective } from "../src/draw.ts";
import { draw } from "../src/draw.ts";
import type { Position, Side } from "../src/events.ts";
import { tileNumber } from "../src/paint.ts";
import { showLog, showSquad } from "../src/panels.ts";
import { parseRecording } from "../src/recording.ts";
import type { BattleState, Unit } from "../src/state.ts";
import { otherSide, stateAfter } from "../src/state.ts";
import { writeLog } from "../src/timeline.ts";
import type { Part } from "./screen.ts";
import { drawFog } from "../src/terrain.ts";
import { emptyPart, paper } from "./screen.ts";

const TEXT = readFileSync(new URL("battle.jsonl", import.meta.url), "utf8");
const recording = parseRecording(TEXT);
const SIDES = ["soldiers", "aliens"] as const;
const SCENE = { attack: null, heights: false, level: 1, plan: null };
const SOMEWHERE_ELSE: Position = [0, 0, 0];

/** Return the living units that a side does not see. */
function hiddenFrom({ sight, units }: BattleState, side: Side): readonly Unit[] {
  return [...units.values()].filter(
    ({ hp, setup }) => hp > 0 && setup.side !== side && !sight[side].spotted.has(setup.id),
  );
}

/** Return everything that is drawn and written about a battle at some moment. */
function screenOf(state: BattleState, perspective: Perspective): readonly string[] {
  const { map } = state;
  const { context, drawn } = paper(map);
  draw(context, { ...SCENE, map, perspective, remember: false, state });
  const lists = SIDES.map((side) => {
    const { element, part } = emptyPart();
    showSquad(element, state, side, { choices: [], perspective, selected: null });
    return part.parts.map(({ classes, text }) => `${text} ${[...classes].join(" ")}`).join("\n");
  });
  return [...drawn, ...lists];
}

void test("Nothing on the screen depends on an enemy that a side does not see", () => {
  let compared = 0;
  for (let count = 1; count < recording.events.length; count += 15) {
    for (const side of SIDES) {
      const state = stateAfter(recording, count);
      state.acting = null;
      const before = screenOf(state, side);
      const everything = screenOf(state, "everything");
      for (const enemy of hiddenFrom(state, side)) {
        state.acting = enemy.setup.id;
        enemy.position = SOMEWHERE_ELSE;
        enemy.hp = 1;
        enemy.overwatch = true;
        assert.deepEqual(screenOf(state, side), before);
        assert.notDeepEqual(screenOf(state, "everything"), everything);
        compared += 1;
      }
    }
  }
  assert.ok(compared > 50);
});

void test("What a side does not see is dimmed, and what it never saw is dark", () => {
  const { map } = recording.setup;
  const state = stateAfter(recording, recording.events.length);
  const { explored, tiles } = state.sight.soldiers;
  const ground = map.tiles.filter((tile) => tile[2] === 0);
  const { context, drawn } = paper(map);
  drawFog(context, { ...SCENE, map, perspective: "soldiers", remember: false, state }, 0);
  const strengths = Map.groupBy(ground, (tile) => {
    const [x, y, level] = tile;
    const number = tileNumber(map, [x, y, level]);
    const dimmed = explored.has(number) ? "0.55" : "0.85";
    return tiles.has(number) ? "none" : dimmed;
  });
  for (const strength of ["0.55", "0.85"] as const) {
    const count = drawn.filter((line) => line === `globalAlpha = ${strength}`).length;
    assert.ok(count > 0);
    assert.equal(count, strengths.get(strength)?.length);
  }
  assert.equal(
    drawn.filter((line) => line.startsWith("fillRect")).length,
    ground.length - (strengths.get("none")?.length ?? 0),
  );
});

void test("A side reads only what it learned", () => {
  // Nobody is ever spotted here, so every shot comes from the dark.
  const events = recording.events.filter(({ type }) => type !== "unit_spotted");
  const log = writeLog({ ...recording, events });
  function read(perspective: Perspective, count = events.length): readonly Part[] {
    const { element, part } = emptyPart();
    showLog(element, log, count, perspective);
    return part.parts;
  }
  const names = Map.groupBy(recording.setup.units, ({ side }) => side);
  for (const side of SIDES) {
    const enemies = names.get(otherSide(side)) ?? [];
    const lines = read(side);
    assert.ok(lines.length > 0 && lines.length < read("everything").length);
    const orders = lines.filter(({ className }) => className === "order");
    assert.ok(orders.length > 0);
    const shots = lines.filter(({ text }) => / fires /u.test(text));
    assert.ok(shots.length > 0);
    for (const { text } of [...orders, ...shots]) {
      assert.ok(!enemies.some(({ name }) => text.startsWith(name)), text);
    }
  }
  const [first] = log;
  assert.ok(first);
  assert.equal(read("everything", first.count).length, 1);
  assert.equal(read("everything", first.count - 1).length, 0);
});
