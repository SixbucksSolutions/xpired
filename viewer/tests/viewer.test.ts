import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import { blastRadius } from "../src/attacks.ts";
import type { Event, Position } from "../src/events.ts";
import { parseRecording } from "../src/recording.ts";
import { known, stateAfter } from "../src/state.ts";
import { describePlace } from "../src/terrain.ts";
import { currentAttack, findMoments, writeLog } from "../src/timeline.ts";
import { swingOf } from "../src/walls.ts";

const TEXT = readFileSync(new URL("battle.jsonl", import.meta.url), "utf8");
const recording = parseRecording(TEXT);

function allOf<Type extends Event["type"]>(type: Type): readonly Extract<Event, { type: Type }>[] {
  return recording.events.filter(
    (event): event is Extract<Event, { type: Type }> => event.type === type,
  );
}

void test("Files that are not recordings are refused", () => {
  assert.throws(() => parseRecording("hello"), /Line 1 is not a battle event/u);
  assert.throws(() => parseRecording('{"type":"reloaded","unit":1}'), /not an Xpired recording/u);
  assert.throws(() => parseRecording(TEXT.replace('"format":7', '"format":6')), /not 6/u);
});

void test("The final state matches the recording", () => {
  const state = stateAfter(recording, recording.events.length);
  const killed = allOf("unit_killed").map(({ unit }) => unit);
  assert.ok(killed.length > 0);
  for (const unit of state.units.values()) {
    assert.equal(unit.hp === 0, killed.includes(unit.setup.id));
  }
  for (const { unit, to } of allOf("unit_moved").slice(-1)) {
    assert.deepEqual(known(state.units, unit).position, to);
  }
});

void test("A side remembers ground it can no longer see", () => {
  const { explored, tiles } = stateAfter(recording, recording.events.length).sight.soldiers;
  const lost = allOf("sight_changed").flatMap((event) =>
    event.side === "soldiers" ? event.lost.filter((tile) => !tiles.has(tile)) : [],
  );
  assert.ok(lost.length > 0);
  assert.ok(lost.every((tile) => explored.has(tile)));
  assert.ok([...tiles].every((tile) => explored.has(tile)));
});

void test("Moments cover the whole battle in order", () => {
  const counts = findMoments(recording).map(({ count }) => count);
  assert.equal(counts.at(-1), recording.events.length);
  assert.deepEqual(
    counts,
    [...new Set(counts)].toSorted((left, right) => left - right),
  );
});

void test("A shot stays on screen while its damage plays out", () => {
  const index = recording.events.findIndex(({ type }) => type === "unit_damaged");
  assert.ok(index > 0);
  assert.notEqual(currentAttack(recording, index + 1), null);
  assert.equal(currentAttack(recording, 1), null);
});

void test("A person playing is not told whether the enemy sees their soldiers", () => {
  const { setup, events } = recording;
  const soldiers = new Set(
    setup.units.filter(({ side }) => side === "soldiers").map(({ id }) => id),
  );
  const seen = events.filter(
    (event) => !(event.type === "sight_changed" && event.side === "aliens"),
  );
  const lines = writeLog({ setup, events: seen });
  const fired = events.filter((event) => event.type === "shot_fired" && soldiers.has(event.unit));
  assert.ok(fired.length > 0);
  for (const { text } of lines.filter(({ text: line }) =>
    /^(?:Vega|Kowalski|Okafor)/u.test(line),
  )) {
    assert.doesNotMatch(text, /from the dark/u);
  }
});

void test("A side does not learn who fired from the dark", () => {
  const { setup, events } = recording;
  // Nobody ever spots anybody here, so every shot comes from the dark.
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

void test("An explosion is drawn as wide as its blast", () => {
  assert.equal(blastRadius(4), 2.3);
  assert.equal(blastRadius(9), 3.3);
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
