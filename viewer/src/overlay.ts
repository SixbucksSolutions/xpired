import { describeElsewhere, describeFriends, friendsHurt } from "./blast.ts";
import { pathTo, sameTile, shotAt, throwAt } from "./command.ts";
import type { Blast, Position, Rules, UnitChoices } from "./events.ts";
import { COLORS, FULL_CIRCLE, TILE, center, drawLabel, drawWarning, fillTile } from "./paint.ts";
import type { BattleState } from "./state.ts";
import { known } from "./state.ts";

/** What the person is about to do. */
export interface Plan {
  readonly choices: UnitChoices;
  readonly throwing: boolean;
  readonly hover: Position | null;
  /** What the grenade that is being aimed would do, once the sim engine has said so. */
  readonly blast: Blast | null;
}

/** Return how wide the mark for some cover is, in tiles. */
function markWidth(rules: Rules, cover: number): number {
  if (cover === 0) {
    return 0;
  }
  if (cover < rules.low_cover) {
    return 0.05;
  }
  return cover >= rules.high_cover ? 0.75 : 0.3;
}

/** Which way each side of a tile lies: north, east, south, west, as in the `cover` of a step. */
const SIDES = [
  [0, -1],
  [1, 0],
  [0, 1],
  [-1, 0],
] as const;

/** Tint the tiles a unit can move or throw to. Units are drawn on top of this. */
export function drawReach(context: CanvasRenderingContext2D, plan: Plan, level: number): void {
  const { choices, throwing } = plan;
  const tiles = throwing ? choices.throws : choices.steps.map(({ to }) => to);
  context.fillStyle = throwing ? COLORS.ladder : COLORS.soldiers;
  context.globalAlpha = throwing ? 0.16 : 0.26;
  for (const [x, y] of tiles.filter((tile) => tile[2] === level)) {
    context.fillRect(x * TILE + 1, y * TILE + 1, TILE - 2, TILE - 2);
  }
  context.globalAlpha = 1;
}

function outlineTile(context: CanvasRenderingContext2D, [x, y]: Position, width = 2): void {
  context.strokeStyle = COLORS.danger;
  context.lineWidth = width;
  context.strokeRect(x * TILE + 1, y * TILE + 1, TILE - 2, TILE - 2);
}

/**
 * Return the rows of two tiles whose labels leave some marked tiles free. The labels are above
 * those, or below them at the top of the map. A label is written a row above its tile.
 */
function rowsBeside(marked: readonly Position[]): readonly [first: number, second: number] {
  const rows = marked.map((tile) => tile[1]);
  const top = Math.min(...rows);
  const bottom = Math.max(...rows);
  return top >= 2 ? [top, top - 1] : [bottom + 2, bottom + 3];
}

/**
 * Mark where a grenade would hurt people on the floor of its target, and everybody known to stand
 * in its blast. A label counts the tiles on other floors.
 */
function drawBlast(
  context: CanvasRenderingContext2D,
  state: BattleState,
  { blast, choices: { unit } }: Plan,
  target: Position,
): void {
  const [column, , level] = target;
  outlineTile(context, target);
  if (blast === null) {
    return;
  }
  const here = blast.tiles.filter((tile) => tile[2] === level);
  for (const tile of here) {
    fillTile(context, tile, COLORS.danger, 0.38);
  }
  const friends = friendsHurt(blast, state, unit);
  for (const id of blast.units) {
    const { position } = known(state.units, id);
    if (friends.includes(id)) {
      outlineTile(context, position, 5);
    }
    context.strokeStyle = COLORS.danger;
    context.lineWidth = 3.5;
    context.beginPath();
    context.arc(...center(position), TILE * 0.6, 0, FULL_CIRCLE);
    context.stroke();
  }
  const warning = describeFriends(blast, state, unit);
  const elsewhere = describeElsewhere(blast, level);
  const [first, second] = rowsBeside([target, ...here]);
  if (warning !== null) {
    drawWarning(context, warning, [column, first, level]);
  }
  if (elsewhere !== null) {
    drawLabel(context, elsewhere, [column, warning === null ? first : second, level], COLORS.text);
  }
}

/** Mark each side of a tile that has cover. The better the cover, the longer the mark. */
function drawCover(
  context: CanvasRenderingContext2D,
  tile: Position,
  cover: readonly number[],
  rules: Rules,
): void {
  const [x, y] = center(tile);
  context.strokeStyle = COLORS.ladder;
  context.lineWidth = 5;
  context.lineCap = "round";
  for (const [index, [dx, dy]] of SIDES.entries()) {
    const half = (markWidth(rules, cover[index] ?? 0) * TILE) / 2;
    if (half > 0) {
      const middleX = x + dx * TILE * 0.38;
      const middleY = y + dy * TILE * 0.38;
      context.beginPath();
      context.moveTo(middleX - dy * half, middleY - dx * half);
      context.lineTo(middleX + dy * half, middleY + dx * half);
      context.stroke();
    }
  }
}

function drawPath(
  context: CanvasRenderingContext2D,
  from: Position,
  path: readonly Position[],
): void {
  context.strokeStyle = COLORS.text;
  context.lineWidth = 2;
  context.lineJoin = "round";
  context.setLineDash([5, 4]);
  context.beginPath();
  context.moveTo(...center(from));
  for (const tile of path) {
    context.lineTo(...center(tile));
  }
  context.stroke();
  context.setLineDash([]);
}

/**
 * Show the chances to hit, and what a click on the tile under the pointer would do. While somebody
 * aims a grenade, show only what that would do.
 */
export function drawAim(
  context: CanvasRenderingContext2D,
  state: BattleState,
  plan: Plan,
  level: number,
): void {
  const { choices, throwing, hover } = plan;
  const { position } = known(state.units, choices.unit);
  if (throwing) {
    if (hover !== null && throwAt(choices, hover) !== null) {
      drawBlast(context, state, plan, hover);
    }
    return;
  }
  const aimed = hover === null ? null : shotAt(choices, state, hover);
  if (hover !== null && aimed === null) {
    const step = choices.steps.find(({ to }) => sameTile(to, hover));
    if (step !== undefined) {
      drawPath(context, position, pathTo(choices, hover));
      drawCover(context, hover, step.cover, state.rules);
    }
  }
  for (const shot of choices.shots) {
    const target = known(state.units, shot.target).position;
    if (shot === aimed) {
      drawPath(context, position, [target]);
    }
    // Of two enemies one above the other, only one can be clicked on.
    if (shotAt(choices, state, [target[0], target[1], level]) === shot) {
      drawLabel(context, `${shot.chance}%`, target, shot === aimed ? COLORS.danger : COLORS.text);
    }
  }
}
