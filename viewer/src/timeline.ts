import type { Event, GrenadeExploded, ShotFired } from "./events.ts";
import type { Recording } from "./recording.ts";
import { applyEvent, stateAfter } from "./state.ts";
import type { LogLine } from "./words.ts";
import { describe } from "./words.ts";

/** A point worth pausing at, with everything that happens quietly after it. */
export interface Moment {
  /** How many events have happened by the end of this moment. */
  readonly count: number;
  /** How long to stay here at normal speed, in milliseconds. */
  readonly duration: number;
}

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
    // Nothing that takes time follows this attack, so add a moment to stop at after it.
    moments.push({ count: events.length, duration: 0 });
  }
  return moments;
}

/** Return the shot or explosion whose consequences are still playing out. */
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
    const line = describe(state, event);
    if (line !== null) {
      lines.push({ unseen: null, ...line, count: index + 1 });
    }
    applyEvent(state, event);
  }
  return lines;
}
