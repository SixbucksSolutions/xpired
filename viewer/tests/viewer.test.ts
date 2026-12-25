/**
 * Most tests here use `battle.jsonl`, a whole battle between two bots with one event on each line.
 * `tests/write_saved_battles.py` writes it again when the format of recordings changes. Some tests
 * cut it short or add events of their own.
 */

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import { sameTile } from "../src/command.ts";
import type { Event, Position } from "../src/events.ts";
import { parseRecording } from "../src/recording.ts";
import { applyEvent, known, stateAfter } from "../src/state.ts";
import { describePlace } from "../src/terrain.ts";
import { currentAttack, findMoments, writeLog } from "../src/timeline.ts";
import { swingOf } from "../src/walls.ts";
import type { LogLine } from "../src/words.ts";

const TEXT = readFileSync(new URL("battle.jsonl", import.meta.url), "utf8");
const recording = parseRecording(TEXT);

/**
 * All events of one kind. `Extract` picks the kinds of events whose `type` is the one asked for, so
 * for "shot_fired" the compiler knows that these are shots.
 */
function allOf<Type extends Event["type"]>(type: Type): readonly Extract<Event, { type: Type }>[] {
  return recording.events.filter(
    (event): event is Extract<Event, { type: Type }> => event.type === type,
  );
}

void test("A side remembers ground it can no longer see", () => {
  const { explored, tiles } = stateAfter(recording, recording.events.length).sight.soldiers;
  const lost = allOf("sight_changed").flatMap((event) =>
    event.side === "soldiers" ? event.lost.filter((tile) => !tiles.has(tile)) : [],
  );
  assert.ok(lost.length > 0);
  assert.ok(lost.every((tile) => explored.has(tile)));
  assert.ok([...tiles].every((tile) => explored.has(tile)));
});

void test("A shot stays on screen while its damage plays out", () => {
  const index = recording.events.findIndex(({ type }) => type === "unit_damaged");
  assert.ok(index > 0);
  assert.notEqual(currentAttack(recording, index + 1), null);
  assert.equal(currentAttack(recording, 1), null);
});

void test("An attack that nothing follows is shown before the last moment", () => {
  for (const type of ["shot_fired", "grenade_exploded"] as const) {
    const count = recording.events.findIndex((event) => event.type === type) + 1;
    assert.ok(count > 0);
    const events = recording.events.slice(0, count);
    const [shown, last] = findMoments({ ...recording, events }).slice(-2);
    assert.deepEqual(shown, { count, duration: 900 });
    assert.deepEqual(last, { count, duration: 0 });
  }
  const moved = recording.events.findIndex((event) => event.type === "unit_moved") + 1;
  const counts = findMoments({ ...recording, events: recording.events.slice(0, moved) });
  assert.deepEqual(
    counts.slice(-2).map(({ count }) => count),
    [moved - 1, moved],
  );
});

void test("A person playing is not told whether the enemy sees their soldiers", () => {
  const { setup, events } = recording;
  const squad = setup.units.filter(({ side }) => side === "soldiers");
  function shotsFromTheDark(log: readonly LogLine[]): readonly LogLine[] {
    return log.filter(
      ({ text }) =>
        text.includes("from the dark") && squad.some(({ name }) => text.startsWith(name)),
    );
  }
  const told = events.filter(
    (event) => !(event.type === "sight_changed" && event.side === "aliens"),
  );
  // Whoever watches the whole recording may read that the aliens did not see the soldier who fired.
  assert.ok(shotsFromTheDark(writeLog(recording)).length > 0);
  assert.deepEqual(shotsFromTheDark(writeLog({ setup, events: told })), []);
});

void test("A side does not learn who fired from the dark", () => {
  const { setup, events } = recording;
  // Without these events, nobody ever sees an enemy, so every shot comes from the dark.
  const unseen = events.filter(({ type }) => type !== "unit_spotted");
  const hidden = writeLog({ setup, events: unseen }).filter(({ text }) => / fires /u.test(text));
  assert.ok(hidden.length > 0);
  for (const line of hidden) {
    assert.match(line.text, /from the dark/u);
    assert.match(line.unseen?.text ?? "", /^Something fires/u);
  }
});

void test("An unseen enemy on overwatch can fire without being named", () => {
  const { setup, events } = recording;
  const [shot] = allOf("shot_fired");
  assert.ok(shot);
  const hidden: Event = { ...shot, reaction: true, unit: 0 };
  const longer = { events: [...events, hidden], setup };
  assert.doesNotThrow(() => stateAfter(longer, longer.events.length));
  assert.match(writeLog(longer).at(-1)?.text ?? "", /^Something fires on overwatch from the dark/u);
});

void test("A door opens and closes, and the enemy may not know who did it", () => {
  const { setup, events } = recording;
  const door = setup.map.obstacles.find(({ starts_open: open }) => open === false);
  const [soldier] = setup.units;
  assert.ok(door?.edge);
  assert.ok(soldier);
  const [x, y, level, axis] = door.edge;
  const at = [x + (axis === 0 ? 0 : 0.5), y + (axis === 0 ? 0.5 : 0)] as const;
  function used(unit: number, isOpen: boolean): Event {
    return { type: "door_used", unit, door: door?.id ?? 0, is_open: isOpen };
  }
  const longer = {
    setup,
    events: [...events.slice(0, 2), used(soldier.id, true), used(0, false)],
  };
  assert.match(
    describePlace(setup.map, stateAfter(longer, 2), at, level),
    / door, closed, opens to the /u,
  );
  assert.match(
    describePlace(setup.map, stateAfter(longer, 3), at, level),
    / door, open to the (?:north|east|south|west), no cover, /u,
  );
  assert.match(
    describePlace(setup.map, stateAfter(longer, 4), at, level),
    / door, closed, opens to the /u,
  );
  const [opened, closed] = writeLog(longer).slice(-2);
  assert.equal(opened?.text, `${soldier.name} opens a ${door.kind}`);
  assert.deepEqual(opened.unseen, { side: "aliens", text: `Something opens a ${door.kind}` });
  assert.equal(closed?.text, `Something closes a ${door.kind}`);
});

void test("The log says that something is in the way of a door", () => {
  const { setup, events } = recording;
  const door = setup.map.obstacles.find(({ starts_open: open }) => open === false);
  const [soldier] = setup.units;
  assert.ok(door);
  assert.ok(soldier);
  const blocked: Event = { type: "door_blocked", unit: soldier.id, door: door.id };
  const opened: Event = { type: "door_used", unit: 0, door: door.id, is_open: true };
  const start = events.slice(0, 2);
  const lines = writeLog({ setup, events: [...start, blocked, opened, blocked] });
  const [first, , last] = lines.slice(-3);
  const rest = `the ${door.kind}, something is in its way`;
  assert.equal(first?.text, `${soldier.name} cannot open ${rest}`);
  assert.deepEqual(first.unseen, { side: "aliens", text: `Something cannot open ${rest}` });
  assert.equal(last?.text, `${soldier.name} cannot close ${rest}`);
});

void test("A door says which way it opens", () => {
  const north = [4, 5, 0, 1] as const;
  const west = [4, 5, 0, 0] as const;
  assert.deepEqual(
    [
      swingOf({ edge: north, swings_into: [4, 4, 0] }),
      swingOf({ edge: north, swings_into: [4, 5, 0] }),
      swingOf({ edge: west, swings_into: [3, 5, 0] }),
      swingOf({ edge: west, swings_into: [4, 5, 0] }),
      swingOf({ edge: west, swings_into: null }),
    ],
    ["north", "south", "west", "east", null],
  );
});

void test("Pointing at a tile names what stands on it and its building", () => {
  const { map } = recording.setup;
  const state = stateAfter(recording, 1);
  function describeTile([x, y, level]: Position): string {
    return describePlace(map, state, [x + 0.5, y + 0.5], level);
  }
  const inside = map.obstacles.flatMap(({ id, kind, tiles }) => {
    const building = map.structures.find(({ obstacles }) => obstacles.includes(id));
    return building === undefined ? [] : tiles.map((tile) => ({ building, kind, tile }));
  });
  assert.ok(inside.length > 0);
  for (const { building, kind, tile } of inside) {
    const text = describeTile(tile);
    assert.ok(text.toLowerCase().startsWith(`${kind}, `), text);
    assert.match(text, / cover, .+ break it · Floor · /u);
    assert.ok(text.endsWith(` · ${building.name}`), text);
  }
  for (const { name, tiles } of map.structures) {
    const roof = tiles.filter((tile) => tile[2] > 0);
    assert.ok(roof.length > 0);
    assert.ok(roof.every((tile) => describeTile(tile) === `Roof · Height 8 · ${name}`));
  }
  const owned = new Set(map.structures.flatMap(({ tiles }) => tiles.map(String)));
  const ladder = map.links.find((link) => !owned.has(String(link.a)));
  assert.ok(ladder !== undefined);
  assert.doesNotMatch(describeTile(ladder.a), / · /u);
});

void test("A building that is about to collapse says so, and leaves only rubble behind", () => {
  const { events, setup } = recording;
  const { map } = setup;
  const [building] = map.structures;
  const [unit] = setup.units;
  assert.ok(building !== undefined && unit !== undefined);
  const roof = building.tiles.find((tile) => tile[2] > 0);
  const floor = building.tiles.find((tile) => tile[2] === 0);
  const support = map.obstacles.find(({ id }) => id === building.supports.at(-1));
  assert.ok(roof !== undefined && floor !== undefined && support !== undefined);
  const rubble = { ...support, kind: "rubble", height: 4, cover: 20, hp: 6 };
  const longer = {
    events: [
      ...events.slice(0, 1),
      { type: "unit_moved", unit: unit.id, to: roof },
      { type: "building_weakened", building: 0, side: "aliens" },
      { type: "building_collapsed", building: 0, rubble: [rubble] },
    ] satisfies Event[],
    setup,
  };
  function describeAt(count: number, [x, y, level]: Position): string {
    const state = stateAfter(longer, count);
    return describePlace(state.map, state, [x + 0.5, y + 0.5], level);
  }
  assert.ok(describeAt(2, roof).endsWith(` · ${building.name}`));
  for (const tile of [roof, floor]) {
    assert.ok(
      describeAt(3, tile).endsWith(
        ` · ${building.name}, about to collapse when the aliens end their turn`,
      ),
    );
  }
  assert.equal(describeAt(4, roof), "");
  assert.equal(describeAt(4, floor), "Floor");
  // Each side saw two enemies in there and lost sight of them, and one right outside.
  const outside = map.links.find((link) =>
    building.tiles.some((tile) => sameTile(tile, link.b)),
  )?.a;
  assert.ok(outside !== undefined);
  const after = stateAfter(longer, 3);
  const markers = Object.values(after.sight).map(({ lastSeen }) => lastSeen);
  assert.equal(markers.length, 2);
  for (const lastSeen of markers) {
    for (const [id, tile] of [roof, floor, outside].entries()) {
      lastSeen.set(id, tile);
    }
  }
  applyEvent(after, { type: "building_collapsed", building: 0, rubble: [rubble] });
  for (const lastSeen of markers) {
    assert.deepEqual([...lastSeen.values()], [outside]);
  }
  assert.deepEqual(
    building.obstacles.filter((id) => after.obstacles.has(id)),
    [support.id],
  );
  assert.equal(known(after.obstacles, support.id).data.kind, "rubble");
  assert.ok(
    after.map.links.every((link) => !building.tiles.some((tile) => sameTile(tile, link.b))),
  );
  assert.equal(after.map.structures.length, map.structures.length);
  const lines = writeLog(longer).slice(-2);
  assert.deepEqual(
    lines.map(({ text, detail, knownTo }) => [text, detail, knownTo.length]),
    [
      [`About to collapse: ${building.name}`, "Comes down when the aliens end their turn", 2],
      [`Collapsed: ${building.name}`, "", 2],
    ],
  );
});
