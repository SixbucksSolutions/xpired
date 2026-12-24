import type { Edge, Order, Position, ThrowGrenade, UnitChoices } from "./events.ts";
import type { BattleState, Obstacle } from "./state.ts";

export function sameTile(one: Position, other: Position): boolean {
  return one[0] === other[0] && one[1] === other[1] && one[2] === other[2];
}

/** Return the tiles a unit walks through to reach a tile, or none if it cannot. */
export function pathTo({ steps }: UnitChoices, tile: Position): readonly Position[] {
  const path: Position[] = [];
  let step = steps.find(({ to }) => sameTile(to, tile));
  while (step !== undefined) {
    const { before, to } = step;
    path.unshift(to);
    step = steps.find((earlier) => sameTile(earlier.to, before));
  }
  return path;
}

/**
 * Return the shot a unit has at whoever stands on a tile, or above or below it. Somebody on the
 * tile itself comes first, and then the first one in the list of shots.
 */
export function shotAt(
  { shots }: UnitChoices,
  { units }: BattleState,
  tile: Position,
): UnitChoices["shots"][number] | null {
  const there = shots.filter(({ target }) => {
    const position = units.get(target)?.position;
    return position?.[0] === tile[0] && position[1] === tile[1];
  });
  const here = there.find(({ target }) => units.get(target)?.position[2] === tile[2]);
  return here ?? there[0] ?? null;
}

/** Return the order that throws a grenade at a tile, or null if it is not offered. */
export function throwAt({ unit, throws }: UnitChoices, tile: Position): ThrowGrenade | null {
  const offered = throws.some((at) => sameTile(at, tile));
  return offered ? { type: "throw_grenade", unit, at: tile } : null;
}

/** Turn a click on a tile into an order, or null when it does not mean one. */
export function orderAt(
  choices: UnitChoices,
  state: BattleState,
  tile: Position,
  throwing: boolean,
): Order | null {
  const { unit } = choices;
  if (throwing) {
    return throwAt(choices, tile);
  }
  const shot = shotAt(choices, state, tile);
  if (shot !== null) {
    return { type: "shoot", unit, target: shot.target };
  }
  const path = pathTo(choices, tile);
  return path.length > 0 ? { type: "move", unit, path } : null;
}

/** An order that needs no target. A door is the first one beside the unit. */
export type SimpleOrder = "overwatch" | "reload" | "use_door";

/** Return an order that needs no target, or null if the unit is not allowed to do it. */
export function simpleOrder(choices: UnitChoices, type: SimpleOrder): Order | null {
  const { unit, doors } = choices;
  if (type === "use_door") {
    const [door] = doors;
    return door === undefined ? null : { type, unit, door };
  }
  return choices[type] ? { type, unit } : null;
}

const COMPASS = ["north", "east", "south", "west"] as const;

/** Return which side of a tile an edge is on. */
export function sideOf([x, y]: Position, [column, row, , axis]: Edge): string {
  // Axis 0 is the west side of a tile and axis 1 the north side.
  const [before, after] = axis === 0 ? [3, 1] : [0, 2];
  return COMPASS[column === x && row === y ? before : after] ?? "";
}

/** Return the doors beside a tile that something is known to be in the way of. */
export function heldDoors(
  { obstacles }: Pick<BattleState, "obstacles">,
  [x, y, level]: Position,
  doors: readonly number[],
): readonly Obstacle[] {
  return [...obstacles.values()].filter(({ data: { edge, id, starts_open: door } }) => {
    if (edge === null || door === null || doors.includes(id) || edge[2] !== level) {
      return false;
    }
    const [across, along] = edge[3] === 0 ? [edge[0] - x, edge[1] - y] : [edge[1] - y, edge[0] - x];
    return along === 0 && (across === 0 || across === 1);
  });
}

/** Return the next unit that can still act after the current one, or null if nobody can. */
export function nextUnit(choices: readonly UnitChoices[], current: number | null): number | null {
  const start = choices.findIndex(({ unit }) => unit === current) + 1;
  const order = [...choices.slice(start), ...choices.slice(0, start)];
  return order.find(({ actions }) => actions > 0)?.unit ?? null;
}

/**
 * Keep the current unit while it can act, and move on to the next one when it cannot. When nobody
 * can act, return the first one, or null if there is none.
 */
export function readyUnit(choices: readonly UnitChoices[], current: number | null): number | null {
  const kept = choices.find(({ unit }) => unit === current);
  if (kept !== undefined && kept.actions > 0) {
    return kept.unit;
  }
  return nextUnit(choices, current) ?? choices[0]?.unit ?? null;
}
