import { sameTile } from "./command.ts";
import type {
  BattleEnded,
  DoorBlocked,
  DoorUsed,
  Event,
  Hit,
  Position,
  ShotFired,
  Side,
  UnitDamaged,
} from "./events.ts";
import { HIGH_COVER, LOW_COVER } from "./paint.ts";
import type { BattleState } from "./state.ts";
import { known, otherSide } from "./state.ts";

export interface LogLine {
  /** How many events have happened once this line is true. */
  readonly count: number;
  readonly text: string;
  /** What a side reads instead when it cannot see who did this. */
  readonly unseen: { readonly side: Side; readonly text: string } | null;
  readonly detail: string;
  readonly tone: "turn" | "order" | "good" | "bad" | "plain";
  /** The sides that know this happened. */
  readonly knownTo: readonly Side[];
}

/** A log line before it has a place in the battle. */
export type Line = Omit<LogLine, "count" | "unseen"> & Partial<Pick<LogLine, "unseen">>;

const BOTH: readonly Side[] = ["soldiers", "aliens"];

const SHOT_RESULTS = {
  cover: "hits the cover",
  critical: "lands a critical hit",
  hit: "hits",
  miss: "misses",
} as const;

export const SIDE_NAMES = { aliens: "Aliens", soldiers: "Soldiers" } as const;

/** What it takes to break an obstacle, in the order of the engine's numbers for it. */
const TOUGHNESS = ["anything can break it", "only explosions can break it", "nothing can break it"];

export function describeCover(cover: number): string {
  if (cover === 0) {
    return "no cover";
  }
  if (cover < LOW_COVER) {
    return "poor cover";
  }
  return cover >= HIGH_COVER ? "high cover" : "low cover";
}

export function describeToughness(toughness: number): string {
  return TOUGHNESS[toughness] ?? "";
}

/** Say in a few words what an explosion takes from somebody, and whether glass is part of it. */
export function describeHit({ damage, glass }: Hit): string {
  if (glass === 0) {
    return `-${damage}`;
  }
  return glass === damage ? `-${damage}, only glass` : `-${damage} with glass`;
}

/** Say when a building that is about to collapse comes down. */
export function describeCollapse(side: Side): string {
  return `when the ${side} end their turn`;
}

/** Name the building a tile belongs to and warn if it is about to collapse, or return nothing. */
export function buildingAt(state: BattleState, tile: Position): string {
  const number = state.map.structures.findIndex(({ tiles }) =>
    tiles.some((own) => sameTile(own, tile)),
  );
  const name = state.map.structures[number]?.name ?? "";
  const side = state.weakened.get(number);
  return side === undefined ? name : `${name}, about to collapse ${describeCollapse(side)}`;
}

function buildingName(state: BattleState, number: number): string {
  return state.map.structures[number]?.name ?? "Building";
}

/** Return a unit's name. A side's view uses an ID it was never told about for unseen units. */
function nameOf(state: BattleState, id: number): string {
  return state.units.get(id)?.setup.name ?? "Something";
}

function describeShot(state: BattleState, shot: ShotFired): Line {
  const enemy = known(state.units, shot.target).setup.side;
  const { spotted, tiles } = state.sight[enemy];
  // A person playing is never told what the enemy sees, so say nothing about it.
  const enemySightKnown = tiles.size > 0;
  const hidden = !state.units.has(shot.unit) || (enemySightKnown && !spotted.has(shot.unit));
  const reaction = shot.reaction ? " on overwatch" : "";
  const dark = hidden ? " from the dark" : "";
  const rest = `fires${reaction}${dark} at ${nameOf(state, shot.target)} and ${SHOT_RESULTS[shot.result]}`;
  return {
    detail: `${shot.chance}% chance, rolled ${shot.roll}, ${describeCover(shot.cover)}`,
    knownTo: BOTH,
    text: `${nameOf(state, shot.unit)} ${rest}`,
    tone: shot.result === "hit" || shot.result === "critical" ? "bad" : "plain",
    unseen: hidden ? { side: enemy, text: `Something ${rest}` } : null,
  };
}

function describeDamage(state: BattleState, { unit, amount, hp, glass }: UnitDamaged): Line {
  const loss = `${nameOf(state, unit)} loses ${amount} health`;
  const part = glass === amount ? "" : `, ${glass} of it`;
  const text = glass === 0 ? loss : `${loss}${part} to flying glass`;
  return { detail: `${hp} left`, knownTo: BOTH, text, tone: "bad" };
}

function describeDoor(state: BattleState, event: DoorBlocked | DoorUsed): Line {
  const { unit } = event;
  const user = state.units.get(unit);
  const { data, isOpen } = known(state.obstacles, event.door);
  const rest =
    event.type === "door_used"
      ? `${event.is_open ? "opens" : "closes"} a ${data.kind}`
      : `cannot ${isOpen ? "close" : "open"} the ${data.kind}, something is in its way`;
  const enemy = user === undefined ? null : otherSide(user.setup.side);
  const hidden = enemy !== null && !state.sight[enemy].spotted.has(unit);
  return {
    detail: "",
    knownTo: BOTH,
    text: `${nameOf(state, unit)} ${rest}`,
    tone: "plain",
    unseen: hidden ? { side: enemy, text: `Something ${rest}` } : null,
  };
}

export function describeEnd(ended: BattleEnded): string {
  if (ended.winner === null) {
    return ended.reason === "eliminated" ? "Nobody is left standing" : "Time ran out";
  }
  return `${SIDE_NAMES[ended.winner]} win in turn ${ended.turn}`;
}

/** Describe an event in a sentence, or return null if it is not worth a line. */
export function describe(state: BattleState, event: Event): Line | null {
  switch (event.type) {
    case "turn_started": {
      const text = `Turn ${event.turn}: ${SIDE_NAMES[event.side]}`;
      return { detail: "", knownTo: BOTH, text, tone: "turn" };
    }
    case "order_given": {
      if (event.order.type !== "move" && event.order.type !== "reload") {
        return null;
      }
      const action = event.order.type === "move" ? "moves" : "reloads";
      const text = `${nameOf(state, event.order.unit)} ${action}`;
      return { detail: event.why, knownTo: [event.side], text, tone: "order" };
    }
    case "overwatch_set": {
      const { name, side } = known(state.units, event.unit).setup;
      return { detail: "", knownTo: [side], text: `${name} goes on overwatch`, tone: "order" };
    }
    case "unit_spotted": {
      const text = `${SIDE_NAMES[event.side]} spot ${nameOf(state, event.unit)}`;
      return { detail: "", knownTo: [event.side], text, tone: "plain" };
    }
    case "enemy_sighted": {
      const text = `${SIDE_NAMES[event.side]} spot ${event.unit.name}`;
      return { detail: "", knownTo: [event.side], text, tone: "plain" };
    }
    case "shot_fired": {
      return describeShot(state, event);
    }
    case "grenade_exploded": {
      const text = `${nameOf(state, event.unit)} throws a grenade`;
      return { detail: "", knownTo: BOTH, text, tone: "bad" };
    }
    case "door_blocked":
    case "door_used": {
      return describeDoor(state, event);
    }
    case "unit_damaged": {
      return describeDamage(state, event);
    }
    case "unit_killed": {
      const text = `${nameOf(state, event.unit)} is dead`;
      return { detail: `Killed by ${nameOf(state, event.by)}`, knownTo: BOTH, text, tone: "bad" };
    }
    case "obstacle_damaged": {
      if (event.hp > 0) {
        return null;
      }
      const { kind } = known(state.obstacles, event.obstacle).data;
      const text = `${kind.charAt(0).toUpperCase()}${kind.slice(1)} destroyed`;
      return { detail: "", knownTo: BOTH, text, tone: "plain" };
    }
    case "building_weakened": {
      const text = `About to collapse: ${buildingName(state, event.building)}`;
      const detail = `Comes down ${describeCollapse(event.side)}`;
      return { detail, knownTo: BOTH, text, tone: "bad" };
    }
    case "building_collapsed": {
      const text = `Collapsed: ${buildingName(state, event.building)}`;
      return { detail: "", knownTo: BOTH, text, tone: "bad" };
    }
    case "battle_ended": {
      return { detail: "", knownTo: BOTH, text: describeEnd(event), tone: "turn" };
    }
    case "battle_started":
    case "unit_moved":
    case "sight_changed":
    case "unit_lost":
    case "unit_revealed":
    case "reloaded": {
      return null;
    }
  }
}
