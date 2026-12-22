import type { Order, Position, UnitChoices } from "./events.ts";
import type { BattleState } from "./state.ts";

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

/** Return the shot a unit has at whoever stands on a tile, whichever floor is showing. */
export function shotAt(
  { shots }: UnitChoices,
  { units }: BattleState,
  [x, y]: Position,
): UnitChoices["shots"][number] | null {
  const shot = shots.find(({ target }) => {
    const position = units.get(target)?.position;
    return position?.[0] === x && position[1] === y;
  });
  return shot ?? null;
}

/** Return what happens if a unit throws its next grenade at a tile, or null if it cannot. */
export function throwAt(
  { throws }: UnitChoices,
  tile: Position,
): UnitChoices["throws"][number] | null {
  return throws.find(({ at }) => sameTile(at, tile)) ?? null;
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
    return throwAt(choices, tile) === null ? null : { type: "throw_grenade", unit, at: tile };
  }
  const shot = shotAt(choices, state, tile);
  if (shot !== null) {
    return { type: "shoot", unit, target: shot.target };
  }
  const path = pathTo(choices, tile);
  return path.length > 0 ? { type: "move", unit, path } : null;
}

/** Return the next unit that can still act after the current one, or null if nobody can. */
export function nextUnit(choices: readonly UnitChoices[], current: number | null): number | null {
  const start = choices.findIndex(({ unit }) => unit === current) + 1;
  const order = [...choices.slice(start), ...choices.slice(0, start)];
  return order.find(({ actions }) => actions > 0)?.unit ?? null;
}
