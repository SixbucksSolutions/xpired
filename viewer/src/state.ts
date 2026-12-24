import { collapse } from "./collapse.ts";
import type { Event, MapData, ObstacleData, Position, Rules, Side, UnitSetup } from "./events.ts";
import { forgetEmptyTiles } from "./memory.ts";
import type { Recording } from "./recording.ts";

export interface Unit {
  readonly setup: UnitSetup;
  position: Position;
  hp: number;
  overwatch: boolean;
}

export interface Obstacle {
  readonly data: ObstacleData;
  hp: number;
  /** Whether it is a door that stands open. */
  isOpen: boolean;
}

/** What one side can see. */
export interface Sight {
  /** In view right now. */
  readonly tiles: Set<number>;
  /** In view now or earlier in the battle. */
  readonly explored: Set<number>;
  readonly spotted: Set<number>;
  /** Where it lost sight of each enemy, until it can see that nobody is there. */
  readonly lastSeen: Map<number, Position>;
}

export interface BattleState {
  readonly rules: Rules;
  /**
   * The map without what collapsed buildings had above the ground. Its `obstacles` are still those
   * from the start of the battle.
   */
  map: MapData;
  /** The buildings about to collapse, each with the side at the end of whose turn that happens. */
  readonly weakened: Map<number, Side>;
  readonly units: Map<number, Unit>;
  readonly obstacles: Map<number, Obstacle>;
  readonly sight: Readonly<Record<Side, Sight>>;
  turn: number;
  side: Side;
  acting: number | null;
}

export function otherSide(side: Side): Side {
  return side === "soldiers" ? "aliens" : "soldiers";
}

/** Look up something the recording has already introduced. */
export function known<Value>(items: ReadonlyMap<number, Value>, id: number): Value {
  const item = items.get(id);
  if (item === undefined) {
    throw new Error(`The recording mentions ${id} before introducing it.`);
  }
  return item;
}

function newSight(): Sight {
  return { explored: new Set(), lastSeen: new Map(), spotted: new Set(), tiles: new Set() };
}

function startState({ setup }: Recording): BattleState {
  return {
    acting: null,
    map: setup.map,
    obstacles: new Map(
      setup.map.obstacles.map((data) => [
        data.id,
        { data, hp: data.hp, isOpen: data.starts_open === true },
      ]),
    ),
    rules: setup.rules,
    side: "soldiers",
    sight: { aliens: newSight(), soldiers: newSight() },
    turn: 1,
    units: new Map(
      setup.units.map((unit) => [
        unit.id,
        { hp: unit.hp, overwatch: false, position: unit.position, setup: unit },
      ]),
    ),
    weakened: new Map(),
  };
}

function startTurn(state: BattleState, turn: number, side: Side): void {
  state.turn = turn;
  state.side = side;
  state.acting = null;
  for (const unit of state.units.values()) {
    if (unit.setup.side === side) {
      unit.overwatch = false;
    }
  }
}

function killUnit(state: BattleState, id: number): void {
  known(state.units, id).overwatch = false;
  for (const { lastSeen, spotted } of Object.values(state.sight)) {
    lastSeen.delete(id);
    spotted.delete(id);
  }
}

function spotUnit({ lastSeen, spotted }: Sight, id: number): void {
  lastSeen.delete(id);
  spotted.add(id);
}

function loseUnit(state: BattleState, side: Side, id: number): void {
  const sight = state.sight[side];
  sight.spotted.delete(id);
  sight.lastSeen.set(id, known(state.units, id).position);
  forgetEmptyTiles(sight, state.map);
}

function damageObstacle(state: BattleState, id: number, hp: number): void {
  if (hp === 0) {
    state.obstacles.delete(id);
  } else {
    known(state.obstacles, id).hp = hp;
  }
}

/** Update the state with one event. The sim engine has already applied every rule. */
export function applyEvent(state: BattleState, event: Event): void {
  switch (event.type) {
    case "turn_started": {
      startTurn(state, event.turn, event.side);
      break;
    }
    case "order_given": {
      state.acting = "unit" in event.order ? event.order.unit : null;
      break;
    }
    case "unit_moved": {
      known(state.units, event.unit).position = event.to;
      break;
    }
    case "sight_changed": {
      const { explored, tiles } = state.sight[event.side];
      for (const tile of event.gained) {
        explored.add(tile);
        tiles.add(tile);
      }
      for (const tile of event.lost) {
        tiles.delete(tile);
      }
      forgetEmptyTiles(state.sight[event.side], state.map);
      break;
    }
    case "unit_spotted": {
      spotUnit(state.sight[event.side], event.unit);
      break;
    }
    case "enemy_sighted": {
      const { hp, overwatch, unit: setup } = event;
      state.units.set(setup.id, { hp, overwatch, position: setup.position, setup });
      spotUnit(state.sight[event.side], setup.id);
      break;
    }
    case "unit_lost": {
      loseUnit(state, event.side, event.unit);
      break;
    }
    case "shot_fired": {
      // A person who is playing may not know which enemy fired.
      const shooter = state.units.get(event.unit);
      if (event.reaction && shooter !== undefined) {
        shooter.overwatch = false;
      }
      break;
    }
    case "obstacle_damaged": {
      damageObstacle(state, event.obstacle, event.hp);
      break;
    }
    case "door_used": {
      known(state.obstacles, event.door).isOpen = event.is_open;
      break;
    }
    case "building_weakened": {
      state.weakened.set(event.building, event.side);
      break;
    }
    case "building_collapsed": {
      collapse(state, event);
      break;
    }
    case "unit_damaged": {
      known(state.units, event.unit).hp = event.hp;
      break;
    }
    case "unit_killed": {
      killUnit(state, event.unit);
      break;
    }
    case "overwatch_set": {
      known(state.units, event.unit).overwatch = true;
      break;
    }
    case "battle_started":
    case "team_briefed":
    case "door_blocked":
    case "unit_revealed":
    case "grenade_exploded":
    case "reloaded":
    case "battle_ended": {
      break;
    }
  }
}

/** Return the state after the first `count` events. */
export function stateAfter(recording: Recording, count: number): BattleState {
  const state = startState(recording);
  for (const event of recording.events.slice(0, count)) {
    applyEvent(state, event);
  }
  return state;
}
