import type { BattleStarted, Event, TeamBriefed } from "./events.ts";

/** A whole battle, or what one side has learned of it so far. */
export interface Recording {
  readonly setup: BattleStarted | TeamBriefed;
  readonly events: readonly Event[];
}

const FORMAT = 15;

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

/** Read a recording, which holds one event per line. */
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

/** Take what the soldiers have learned since the start of a game that a person plays. */
export function recordingOfGame(events: readonly Event[]): Recording {
  const [briefing] = events;
  if (briefing?.type !== "team_briefed") {
    throw new Error("This game does not start with what the soldiers know.");
  }
  return checked(briefing, events);
}

/** Name the map, and the seed too if the recording has it. */
export function titleOf({ setup }: Recording): string {
  const { name } = setup.map;
  return setup.type === "battle_started" ? `${name}, seed ${setup.seed}` : name;
}
