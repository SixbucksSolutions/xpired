import { blastRadius } from "./attacks.ts";
import { pathTo, sameTile, shotAt } from "./command.ts";
import type { Position, Rules, UnitChoices } from "./events.ts";
import { COLORS, FULL_CIRCLE, TILE, center, drawLabel } from "./paint.ts";
import type { BattleState } from "./state.ts";
import { known } from "./state.ts";

/** What the person is about to do. */
export interface Plan {
  readonly choices: UnitChoices;
  readonly throwing: boolean;
  readonly hover: Position | null;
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

/** Which way each side of a tile lies, in the order the engine lists cover. */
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

function drawBlast(context: CanvasRenderingContext2D, tile: Position, blast: number): void {
  const [x, y] = center(tile);
  context.strokeStyle = COLORS.danger;
  context.fillStyle = "rgb(255 111 77 / 22%)";
  context.lineWidth = 2;
  context.beginPath();
  context.arc(x, y, TILE * blastRadius(blast), 0, FULL_CIRCLE);
  context.fill();
  context.stroke();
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

/** Show the odds of every shot, and what a click on the tile under the pointer would do. */
export function drawAim(
  context: CanvasRenderingContext2D,
  state: BattleState,
  plan: Plan,
  level: number,
): void {
  const { choices, throwing, hover } = plan;
  const { position } = known(state.units, choices.unit);
  if (throwing) {
    const [grenade] = choices.grenades;
    if (grenade && hover !== null && choices.throws.some((tile) => sameTile(tile, hover))) {
      drawBlast(context, hover, grenade.blast);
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
