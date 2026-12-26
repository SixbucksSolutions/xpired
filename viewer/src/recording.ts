import type { BattleStarted, Event, TeamBriefed } from "./events.ts";

/**
 * A battle as a list of events, the first of which holds the map and the units. It is either
 * everything that happened, which starts with `battle_started`, or what the soldiers learned, which
 * starts with `team_briefed` and has neither the seed nor the aliens.
 */
export interface Recording {
  readonly setup: BattleStarted | TeamBriefed;
  readonly events: readonly Event[];
}

/**
 * The same number as `FORMAT` in `src/xpired/events.py`. It goes up when old recordings no longer
 * work. `docs/adr/0006-old-saves-keep-working.md` says what we promise about old battles.
 */
const FORMAT = 17;

/**
 * Checks no more than that there is a `type`. The sim engine wrote the rest, and `format` says
 * whether we can read it.
 */
function isEvent(value: unknown): value is Event {
  return typeof value === "object" && value !== null && "type" in value;
}

function parseLine(line: string, index: number): Event {
  let value: unknown = null;
  try {
    value = JSON.parse(line);
  } catch {
    // The check below reports a line that is not JSON.
  }
  if (!isEvent(value)) {
    throw new Error(`Line ${index + 1} is not a battle event.`);
  }
  return value;
}

function checked(setup: Recording["setup"], events: readonly Event[]): Recording {
  if (setup.format !== FORMAT) {
    throw new Error(`This viewer reads format ${FORMAT}, not ${setup.format}.`);
  }
  return { events, setup };
}

export function parseRecording(text: string): Recording {
  const events = text
    .trim()
    .split("\n")
    .map((line, index) => parseLine(line, index));
  const [setup] = events;
  if (setup?.type !== "battle_started") {
    throw new Error("This file is not an Xpired recording.");
  }
  return checked(setup, events);
}

export function recordingOfGame(events: readonly Event[]): Recording {
  const [briefing] = events;
  if (briefing?.type !== "team_briefed") {
    throw new Error("This game does not start with what the soldiers know.");
  }
  return checked(briefing, events);
}

export function titleOf({ setup }: Recording): string {
  const { name } = setup.map;
  return setup.type === "battle_started" ? `${name}, seed ${setup.seed}` : name;
}
