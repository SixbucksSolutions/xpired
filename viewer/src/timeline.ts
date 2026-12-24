/**
 * Cuts the events of a battle into moments for the playback, and writes its log.
 *
 * A battle has many events that nobody wants to wait for. A step causes `unit_moved` and then
 * `sight_changed`, and both belong into one picture. So an event with a duration starts a new
 * moment, and one with a duration of 0 joins the moment before it. For example:
 *
 * - `turn_started` takes 700 milliseconds. This is the first moment, and 1 event has happened.
 * - `unit_moved` takes 130, and `sight_changed` takes 0. Together they are the second one, and 3
 *   events have happened.
 * - `shot_fired` takes 900. This is the third one, and 4 events have happened.
 */

import type { Event, GrenadeExploded, ShotFired } from "./events.ts";
import type { Recording } from "./recording.ts";
import { applyEvent, stateAfter } from "./state.ts";
import type { LogLine } from "./words.ts";
import { describe } from "./words.ts";

export interface Moment {
  /** How many events have happened by now, counted from the start of the battle. */
  readonly count: number;
  /** Milliseconds at normal speed, until the next moment. */
  readonly duration: number;
}

/** In milliseconds. With 0, an event shares the picture of the one before it. */
const DURATIONS: Readonly<Record<Event["type"], number>> = {
  battle_started: 600,
  team_briefed: 600,
  turn_started: 700,
  order_given: 350,
  unit_moved: 130,
  sight_changed: 0,
  unit_spotted: 250,
  enemy_sighted: 250,
  unit_lost: 0,
  unit_revealed: 0,
  shot_fired: 900,
  grenade_exploded: 900,
  obstacle_damaged: 0,
  door_used: 300,
  door_blocked: 700,
  building_weakened: 1200,
  building_collapsed: 1200,
  unit_damaged: 400,
  unit_killed: 800,
  overwatch_set: 300,
  reloaded: 300,
  battle_ended: 0,
};

/**
 * What can follow from a shot or an explosion. Its line or its flash stays on the map during these.
 */
const AFTERMATH: ReadonlySet<Event["type"]> = new Set([
  "battle_ended",
  "building_weakened",
  "enemy_sighted",
  "obstacle_damaged",
  "unit_revealed",
  "sight_changed",
  "unit_damaged",
  "unit_killed",
  "unit_lost",
  "unit_spotted",
]);

function isAttack(event: Event | undefined): event is GrenadeExploded | ShotFired {
  return event?.type === "shot_fired" || event?.type === "grenade_exploded";
}

/**
 * Only the next event with a duration tells where a moment ends. So each one is added when the one
 * after it starts, and the last one after the loop.
 */
export function findMoments({ events }: Recording): readonly Moment[] {
  const moments: Moment[] = [];
  let duration = 0;
  for (const [index, event] of events.entries()) {
    const next = DURATIONS[event.type];
    if (next > 0 && index > 0) {
      moments.push({ count: index, duration });
      duration = next;
    } else if (index === 0) {
      duration = next;
    }
  }
  moments.push({ count: events.length, duration });
  if (isAttack(events[moments.at(-2)?.count ?? 0])) {
    /*
     * Playback stops as soon as it gets to the last moment. If that were this attack, nobody would
     * see it for its 900 milliseconds. So one more moment follows, with the same events.
     */
    moments.push({ count: events.length, duration: 0 });
  }
  return moments;
}

/**
 * Goes back from the newest event. If it finds an attack behind nothing but its consequences, that
 * attack is still on screen.
 */
export function currentAttack(
  { events }: Recording,
  count: number,
): GrenadeExploded | ShotFired | null {
  for (let index = count - 1; index >= 0; index -= 1) {
    const event = events[index];
    if (isAttack(event)) {
      return event;
    }
    if (event === undefined || !AFTERMATH.has(event.type)) {
      return null;
    }
  }
  return null;
}

export function writeLog(recording: Recording): readonly LogLine[] {
  const state = stateAfter(recording, 0);
  const lines: LogLine[] = [];
  for (const [index, event] of recording.events.entries()) {
    /*
     * `state` is still the one before the event. Afterward, an obstacle that broke would be gone,
     * and nobody could look up its name.
     */
    const line = describe(state, event);
    if (line !== null) {
      lines.push({ unseen: null, ...line, count: index + 1 });
    }
    applyEvent(state, event);
  }
  return lines;
}
