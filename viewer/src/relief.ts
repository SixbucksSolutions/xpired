/** Says how high the ground is, and shows its steps and cliffs. */

import type { MapData, Position, Rules, Slope } from "./events.ts";
import { COLORS, TILE } from "./paint.ts";

/** Which way is up on a slope, in the order the engine counts directions. */
const WAYS_UP = [
  { name: "north", dx: 0, dy: -1 },
  { name: "east", dx: 1, dy: 0 },
  { name: "south", dx: 0, dy: 1 },
  { name: "west", dx: -1, dy: 0 },
] as const;

/** Where the ground changes height, on the west (axis 0) or north (axis 1) side of a tile. */
export interface Step {
  readonly tile: Position;
  readonly axis: 0 | 1;
  /** How much higher this tile is there than the one across the edge. */
  readonly rise: number;
}

export function slopeAt({ slopes }: MapData, [x, y, level]: Position): Slope | undefined {
  return slopes.find((slope) => slope[0] === x && slope[1] === y && slope[2] === level);
}

/** Return the direction in which a tile rises, or undefined if it is level. */
export function wayUp(map: MapData, tile: Position): (typeof WAYS_UP)[number] | undefined {
  return WAYS_UP[slopeAt(map, tile)?.[3] ?? -1];
}

/** Return how high a tile is at a side or a corner, or in the middle when both numbers are 0. */
export function heightToward(map: MapData, tile: Position, dx: number, dy: number): number | null {
  const [x, y, level] = tile;
  const surface = map.levels[level];
  if (surface === undefined || (surface.ground[y]?.[x] ?? " ") === " ") {
    return null;
  }
  const low = surface.heights[y]?.[x] ?? 0;
  const slope = slopeAt(map, tile);
  const up = wayUp(map, tile);
  if (slope === undefined || up === undefined) {
    return low;
  }
  return low + (slope[4] / 2) * (1 + dx * up.dx + dy * up.dy);
}

/** Return how high somebody on a tile stands, or 0 where there is no tile. */
export function heightOf(map: MapData, tile: Position): number {
  return heightToward(map, tile, 0, 0) ?? 0;
}

/** Say how high a tile is and which way it slopes, or return nothing for level ground at 0. */
export function describeHeight(map: MapData, tile: Position): string {
  const height = heightOf(map, tile);
  const up = wayUp(map, tile);
  const slope = up === undefined ? "" : `, slopes up to the ${up.name}`;
  if (height === 0 && slope === "") {
    return "";
  }
  return `Height ${height < 0 ? "−" : ""}${Math.abs(height)}${slope}`;
}

/** List every edge on a level where the two tiles do not meet at the same height. */
export function stepsOn(map: MapData, level: number): readonly Step[] {
  const steps: Step[] = [];
  for (let y = 0; y < map.height; y += 1) {
    for (let x = 0; x < map.width; x += 1) {
      const tile: Position = [x, y, level];
      for (const axis of [0, 1] as const) {
        const [dx, dy] = axis === 0 ? [-1, 0] : [0, -1];
        const here = heightToward(map, tile, dx, dy);
        const there = heightToward(map, [x + dx, y + dy, level], -dx, -dy);
        if (here !== null && there !== null && here !== there) {
          steps.push({ axis, rise: here - there, tile });
        }
      }
    }
  }
  return steps;
}

/** Draw a line where the height changes, thick and with ticks on the low side for a cliff. */
function drawStep(
  context: CanvasRenderingContext2D,
  { axis, rise, tile: [x, y] }: Step,
  rules: Rules,
): void {
  const [left, top] = [x * TILE, y * TILE];
  // Nobody can climb it.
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
