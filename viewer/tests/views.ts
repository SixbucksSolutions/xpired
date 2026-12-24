/**
 * Prints what the page would show of some battles. This is a program and not a test:
 * `tests/test_viewer.py` starts it, and compares the answers with what is true in the sim engine.
 *
 * Each line of the input is a battle with its events, and `counts` says how many of them had
 * happened at the start and after each order. For each line, it prints a list of what one side sees
 * at these points.
 */

import { readFileSync } from "node:fs";

import type { Event, Position, Side } from "../src/events.ts";
import type { Recording } from "../src/recording.ts";
import { parseRecording, recordingOfGame } from "../src/recording.ts";
import type { BattleState } from "../src/state.ts";
import { applyEvent, stateAfter } from "../src/state.ts";

interface Battle {
  readonly events: readonly Event[];
  /** Whether these are the events that a player is told, and not everything that happened */
  readonly played: boolean;
  readonly side: Side;
  readonly counts: readonly number[];
}

function sorted(numbers: Iterable<number>): readonly number[] {
  return [...numbers].toSorted((left, right) => left - right);
}

function viewOf(state: BattleState, side: Side): object {
  const { lastSeen, spotted, tiles } = state.sight[side];
  const units = [...state.units.values()].filter(
    ({ hp, setup }) => hp > 0 && (setup.side === side || spotted.has(setup.id)),
  );
  const markers: Record<number, Position> = Object.fromEntries(lastSeen);
  return {
    turn: state.turn,
    active: state.side,
    sight: sorted(tiles),
    units: Object.fromEntries(
      units.map(({ hp, overwatch, position, setup }) => [setup.id, [position, hp, overwatch]]),
    ),
    markers,
    obstacles: Object.fromEntries(
      [...state.obstacles].map(([id, { hp, isOpen }]) => [id, [hp, isOpen]]),
    ),
    collapsing: sorted(state.weakened.keys()),
    tiles: state.map.tiles.length,
  };
}

function recordingOf({ events, played }: Battle): Recording {
  return played
    ? recordingOfGame(events)
    : parseRecording(events.map((event) => JSON.stringify(event)).join("\n"));
}

for (const line of readFileSync(0, "utf8").trim().split("\n")) {
  // `test_viewer.py` wrote these lines, so there is nothing to check.
  // oxlint-disable-next-line typescript/no-unsafe-type-assertion
  const battle = JSON.parse(line) as Battle;
  const { events } = battle;
  const state = stateAfter(recordingOf(battle), 0);
  let done = 0;
  const views = battle.counts.map((count) => {
    for (const event of events.slice(done, count)) {
      applyEvent(state, event);
    }
    done = count;
    return viewOf(state, battle.side);
  });
  process.stdout.write(`${JSON.stringify(views)}\n`);
}
