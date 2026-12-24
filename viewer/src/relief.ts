/**
 * How high the ground is at any place, and the lines where its height changes.
 *
 * A slope is one even plane. It is `low` high on one side and `rise` higher on the opposite one,
 * which is where `up` points. Its middle is half of the rise higher, and that is how high somebody
 * on it stands.
 */

import type { MapData, Position, Rules } from "./events.ts";
import { COLORS, TILE } from "./paint.ts";
import { HEIGHT, RISE, UP, tileAt, tilesOn } from "./tiles.ts";

/** The order counts: `up` in a tile is the index in this list. */
const WAYS_UP = [
  { name: "north", dx: 0, dy: -1 },
  { name: "east", dx: 1, dy: 0 },
  { name: "south", dx: 0, dy: 1 },
  { name: "west", dx: -1, dy: 0 },
] as const;

/**
 * An edge where the two tiles are not equally high. Axis 0 is the west side of `tile`, and axis 1
 * its north side.
 */
export interface Step {
  readonly tile: Position;
  readonly axis: 0 | 1;
  /** How much higher this tile is than the one across the edge. Below 0, it is the lower one. */
  readonly rise: number;
}

export interface Slope {
  readonly up: (typeof WAYS_UP)[number];
  readonly low: number;
  readonly rise: number;
}

export function slopeAt(map: MapData, position: Position): Slope | undefined {
  const tile = tileAt(map, position);
  const up = WAYS_UP[tile?.[UP] ?? -1];
  if (tile === undefined || up === undefined || tile[RISE] === 0) {
    return undefined;
  }
  return { low: tile[HEIGHT], rise: tile[RISE], up };
}

/**
 * Returns how high a tile is at one of its sides or corners, or null where there is no tile. `dx`
 * and `dy` say which one: [1, 0] is the middle of the east side, [-1, -1] is the northwest corner,
 * and [0, 0] is the middle of the tile.
 *
 * Take a slope that is 0 high in the west and 4 in the east. Toward the east, the bracket is 1 + 1,
 * so the height is 0 + 2 * 2 = 4. In the middle it is 2, and toward the west 0. Toward the north it
 * is 2 again, because that is across the slope.
 */
export function heightToward(map: MapData, tile: Position, dx: number, dy: number): number | null {
  const slope = slopeAt(map, tile);
  if (slope === undefined) {
    return tileAt(map, tile)?.[HEIGHT] ?? null;
  }
  const { low, rise, up } = slope;
  return low + (rise / 2) * (1 + dx * up.dx + dy * up.dy);
}

export function heightOf(map: MapData, tile: Position): number {
  return heightToward(map, tile, 0, 0) ?? 0;
}

export function describeHeight(map: MapData, tile: Position): string {
  const height = heightOf(map, tile);
  const up = slopeAt(map, tile)?.up;
  const slope = up === undefined ? "" : `, slopes up to the ${up.name}`;
  if (height === 0 && slope === "") {
    return "";
  }
  return `Height ${height < 0 ? "−" : ""}${Math.abs(height)}${slope}`;
}

/**
 * Each tile looks only west and north. Its east side is the west side of the next tile, which would
 * find the same step again. Heights are compared in the middle of a side, and that goes for all of
 * it.
 */
export function stepsOn(map: MapData, level: number): readonly Step[] {
  const steps: Step[] = [];
  for (const tile of tilesOn(map, level)) {
    const [x, y] = tile;
    for (const axis of [0, 1] as const) {
      const [dx, dy] = axis === 0 ? [-1, 0] : [0, -1];
      const here = heightToward(map, tile, dx, dy);
      const there = heightToward(map, [x + dx, y + dy, level], -dx, -dy);
      if (here !== null && there !== null && here !== there) {
        steps.push({ axis, rise: here - there, tile });
      }
    }
  }
  return steps;
}

function drawStep(
  context: CanvasRenderingContext2D,
  { axis, rise, tile: [x, y] }: Step,
  rules: Rules,
): void {
  const [left, top] = [x * TILE, y * TILE];
  // Nobody can climb a cliff. It gets a thick line with five ticks that point to its low side.
  const cliff = Math.abs(rise) > rules.highest_step;
  context.lineWidth = cliff ? 3 : 1;
  context.beginPath();
  context.moveTo(left, top);
  context.lineTo(left + axis * TILE, top + (1 - axis) * TILE);
  context.stroke();
  if (cliff) {
    const tick = rise > 0 ? -7 : 7;
    context.lineWidth = 1.5;
    context.beginPath();
    for (let along = TILE / 10; along < TILE; along += TILE / 5) {
      const [fromX, fromY] = axis === 0 ? [left, top + along] : [left + along, top];
      context.moveTo(fromX, fromY);
      context.lineTo(fromX + (axis === 0 ? tick : 0), fromY + (axis === 0 ? 0 : tick));
    }
    context.stroke();
  }
}

export function drawRelief(
  context: CanvasRenderingContext2D,
  map: MapData,
  level: number,
  rules: Rules,
): void {
  context.strokeStyle = COLORS.relief;
  context.lineCap = "butt";
  context.lineJoin = "miter";
  for (const step of stepsOn(map, level)) {
    drawStep(context, step, rules);
  }
}
