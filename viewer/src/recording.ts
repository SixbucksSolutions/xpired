import type { BattleStarted, Event } from "./events.ts";

export interface Recording {
  readonly setup: BattleStarted;
  readonly events: readonly Event[];
}

const FORMAT = 12;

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

/** Read a recording, which holds one event per line. */
export function parseRecording(text: string): Recording {
  const events = text
    .trim()
    .split("\n")
    .map((line, index) => parseLine(line, index));
  return recordingOf(events);
}

/** Check that a list of events starts a battle this viewer can show. */
export function recordingOf(events: readonly Event[]): Recording {
  const [setup] = events;
  if (setup?.type !== "battle_started") {
    throw new Error("This file is not an Xpired recording.");
  }
  if (setup.format !== FORMAT) {
    throw new Error(`This viewer reads format ${FORMAT}, not ${setup.format}.`);
  }
  return { events, setup };
}
