/** Shows how high the ground is: shades, slopes, steps and cliffs. */

import type { MapData, Position, Slope } from "./events.ts";
import { COLORS, TILE, center, fillTile } from "./paint.ts";

/** Nobody can climb a step that is higher than this. */
const HIGHEST_STEP = 4;
/** How much lighter or darker each step of height makes the ground. */
const LIGHTER = 0.022;
const DARKER = 0.07;
const MOST_SHADE = 0.4;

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

function slopeAt({ slopes }: MapData, [x, y, level]: Position): Slope | undefined {
  return slopes.find((slope) => slope[0] === x && slope[1] === y && slope[2] === level);
}

/** Return how high a tile is on one side, or in the middle when both numbers are 0. */
function heightToward(map: MapData, tile: Position, dx: number, dy: number): number | null {
  const [x, y, level] = tile;
  const surface = map.levels[level];
  if (surface === undefined || (surface.ground[y]?.[x] ?? " ") === " ") {
    return null;
  }
  const low = surface.heights[y]?.[x] ?? 0;
  const slope = slopeAt(map, tile);
  const up = slope && WAYS_UP[slope[3]];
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
  const up = WAYS_UP[slopeAt(map, tile)?.[3] ?? -1];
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

/** Make high ground lighter and ditches darker. A roof has a color of its own. */
export function shadeHeight(context: CanvasRenderingContext2D, map: MapData, tile: Position): void {
  const height = tile[2] === 0 ? heightOf(map, tile) : 0;
  if (height > 0) {
    fillTile(context, tile, "#fff", Math.min(MOST_SHADE, height * LIGHTER));
  } else if (height < 0) {
    fillTile(context, tile, "#000", Math.min(MOST_SHADE, -height * DARKER));
  }
}

/** Draw a line where the height changes, thick and with ticks on the low side for a cliff. */
function drawStep(context: CanvasRenderingContext2D, { axis, rise, tile: [x, y] }: Step): void {
  const [left, top] = [x * TILE, y * TILE];
  const cliff = Math.abs(rise) > HIGHEST_STEP;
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

/** Draw an arrowhead that points up a slope, or two of them when it is steep. */
function drawSlope(context: CanvasRenderingContext2D, [column, row, , up, rise]: Slope): void {
  const way = WAYS_UP[up];
  if (way === undefined) {
    return;
  }
  const { dx, dy } = way;
  const [x, y] = center([column, row, 0]);
  context.lineWidth = 1.5;
  context.beginPath();
  for (const ahead of rise > 2 ? [-1, 6] : [3]) {
    context.moveTo(x + dx * (ahead - 5) - dy * 7, y + dy * (ahead - 5) - dx * 7);
    context.lineTo(x + dx * ahead, y + dy * ahead);
    context.lineTo(x + dx * (ahead - 5) + dy * 7, y + dy * (ahead - 5) + dx * 7);
  }
  context.stroke();
}

export function drawRelief(context: CanvasRenderingContext2D, map: MapData, level: number): void {
  context.strokeStyle = COLORS.relief;
  context.lineCap = "butt";
  context.lineJoin = "miter";
  for (const slope of map.slopes) {
    if (slope[2] === level) {
      drawSlope(context, slope);
    }
  }
  for (const step of stepsOn(map, level)) {
    drawStep(context, step);
  }
}
