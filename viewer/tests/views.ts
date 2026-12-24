import { readFileSync } from "node:fs";

import type { Event, Position, Side } from "../src/events.ts";
import type { Recording } from "../src/recording.ts";
import { parseRecording, recordingOfGame } from "../src/recording.ts";
import type { BattleState } from "../src/state.ts";
import { applyEvent, stateAfter } from "../src/state.ts";

interface Battle {
  readonly events: readonly Event[];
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
