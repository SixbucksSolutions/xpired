import { sameTile } from "./command.ts";
import type {
  BattleEnded,
  DoorBlocked,
  DoorUsed,
  Event,
  Position,
  Rules,
  ShotFired,
  Side,
} from "./events.ts";
import type { BattleState } from "./state.ts";
import { known, otherSide } from "./state.ts";

export interface LogLine {
  /** The line is shown once this many events have happened. */
  readonly count: number;
  readonly text: string;
  /** What one side reads in place of `text`, because it did not see who did this. */
  readonly unseen: { readonly side: Side; readonly text: string } | null;
  readonly detail: string;
  readonly tone: "turn" | "order" | "good" | "bad" | "plain";
  /** Which sides may read this line at all. */
  readonly knownTo: readonly Side[];
}

/** A `LogLine` without its `count`, which `writeLog` adds. `unseen` may be left out. */
export type Line = Omit<LogLine, "count" | "unseen"> & Partial<Pick<LogLine, "unseen">>;

const BOTH: readonly Side[] = ["soldiers", "aliens"];

const SHOT_RESULTS = {
  cover: "hits the cover",
  critical: "lands a critical hit",
  hit: "hits",
  miss: "misses",
} as const;

export const SIDE_NAMES = { aliens: "Aliens", soldiers: "Soldiers" } as const;

/** The `toughness` of an obstacle is the index in this list. */
const TOUGHNESS = ["anything can break it", "only explosions can break it", "nothing can break it"];

export function describeCover(rules: Rules, cover: number): string {
  if (cover === 0) {
    return "no cover";
  }
  if (cover < rules.low_cover) {
    return "poor cover";
  }
  return cover >= rules.high_cover ? "high cover" : "low cover";
}

export function describeToughness(toughness: number): string {
  return TOUGHNESS[toughness] ?? "";
}

export function describeCollapse(side: Side): string {
  return `when the ${side} end their turn`;
}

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

/**
 * During a game, the ID is 0 when the soldiers do not know which unit it was. Nobody has that ID.
 */
function nameOf(state: BattleState, id: number): string {
  return state.units.get(id)?.setup.name ?? "Something";
}

/** During a game, the soldiers are not told these numbers when they do not see who fired. */
function describeOdds({ rules }: BattleState, { chance, cover, roll }: ShotFired): string {
  return chance === null || cover === null || roll === null
    ? ""
    : `${chance}% chance, rolled ${roll}, ${describeCover(rules, cover)}`;
}

function describeShot(state: BattleState, shot: ShotFired): Line {
  const enemy = known(state.units, shot.target).setup.side;
  const { spotted, tiles } = state.sight[enemy];
  /*
   * During a game, the page is never told what the aliens see. So it must not claim that a soldier
   * fired from the dark.
   */
  const enemySightKnown = tiles.size > 0;
  const hidden = !state.units.has(shot.unit) || (enemySightKnown && !spotted.has(shot.unit));
  const reaction = shot.reaction ? " on overwatch" : "";
  const dark = hidden ? " from the dark" : "";
  const rest = `fires${reaction}${dark} at ${nameOf(state, shot.target)} and ${SHOT_RESULTS[shot.result]}`;
  return {
    detail: describeOdds(state, shot),
    knownTo: BOTH,
    text: `${nameOf(state, shot.unit)} ${rest}`,
    tone: shot.result === "hit" || shot.result === "critical" ? "bad" : "plain",
    unseen: hidden ? { side: enemy, text: `Something ${rest}` } : null,
  };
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
      const text = `${nameOf(state, event.unit)} loses ${event.amount} health`;
      return { detail: `${event.hp} left`, knownTo: BOTH, text, tone: "bad" };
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
    case "team_briefed":
    case "unit_moved":
    case "sight_changed":
    case "unit_lost":
    case "unit_revealed":
    case "reloaded": {
      return null;
    }
  }
}
