/**
 * Turns what a person clicks or types into an order. The server has said what each unit can do, in
 * `UnitChoices`, and this only looks it up. It never works out whether something is allowed.
 */

import type { Edge, Order, Position, ThrowGrenade, UnitChoices } from "./events.ts";
import type { BattleState, Obstacle } from "./state.ts";

/**
 * `one === other` would ask whether both are the same list in memory, not whether the numbers are
 * equal.
 */
export function sameTile(one: Position, other: Position): boolean {
  return one[0] === other[0] && one[1] === other[1] && one[2] === other[2];
}

/**
 * The sim engine has already worked out the cheapest way to every tile, and each step says only
 * which tile comes `before` it. So this goes backward from the goal, up to the tile where the unit
 * stands. No step leads to that one, and the loop ends. If the goal cannot be reached, the path is
 * empty.
 */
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
 * Finds the shot at whoever stands on a tile, or above or below it. An enemy on this very level
 * counts first, and otherwise the first one in the list of shots.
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

export function throwAt({ unit, throws }: UnitChoices, tile: Position): ThrowGrenade | null {
  const offered = throws.some((at) => sameTile(at, tile));
  return offered ? { type: "throw_grenade", unit, at: tile } : null;
}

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

/** An order that needs no click on the map. Of several doors, the first one in the list counts. */
export type SimpleOrder = "overwatch" | "reload" | "use_door";

export function simpleOrder(choices: UnitChoices, type: SimpleOrder): Order | null {
  const { unit, doors } = choices;
  if (type === "use_door") {
    const [door] = doors;
    return door === undefined ? null : { type, unit, door };
  }
  return choices[type] ? { type, unit } : null;
}

const COMPASS = ["north", "east", "south", "west"] as const;

/**
 * Says on which side of a tile one of its edges is. An edge with the position of the tile is its
 * west or north side. Otherwise it is named after the next tile, and is our east or south side.
 * `walls.ts` says what an edge is.
 */
export function sideOf([x, y]: Position, [column, row, , axis]: Edge): string {
  const [before, after] = axis === 0 ? [3, 1] : [0, 2];
  return COMPASS[column === x && row === y ? before : after] ?? "";
}

/**
 * Finds the doors beside a tile that the server did not offer. If the unit has actions left,
 * something is in their way.
 */
export function heldDoors(
  { obstacles }: Pick<BattleState, "obstacles">,
  [x, y, level]: Position,
  doors: readonly number[],
): readonly Obstacle[] {
  return [...obstacles.values()].filter(({ data: { edge, id, starts_open: door } }) => {
    if (edge === null || door === null || doors.includes(id) || edge[2] !== level) {
      return false;
    }
    /*
     * The west side of a tile has the X of the tile, and the east side one more. Both have its Y.
     * For north and south, X and Y change places.
     */
    const [across, along] = edge[3] === 0 ? [edge[0] - x, edge[1] - y] : [edge[1] - y, edge[0] - x];
    return along === 0 && (across === 0 || across === 1);
  });
}

/**
 * Goes around the list once, starts after the current unit and ends with it, and takes the first
 * one that has actions left. Without a current unit, it starts at the beginning.
 */
export function nextUnit(choices: readonly UnitChoices[], current: number | null): number | null {
  const start = choices.findIndex(({ unit }) => unit === current) + 1;
  const order = [...choices.slice(start), ...choices.slice(0, start)];
  return order.find(({ actions }) => actions > 0)?.unit ?? null;
}

/**
 * Stays with the current unit as long as it can act. When nobody can, it takes the first in the
 * list.
 */
export function readyUnit(choices: readonly UnitChoices[], current: number | null): number | null {
  const kept = choices.find(({ unit }) => unit === current);
  if (kept !== undefined && kept.actions > 0) {
    return kept.unit;
  }
  return nextUnit(choices, current) ?? choices[0]?.unit ?? null;
}
