/**
 * Shows the height of the ground as a hiking map does: with contour lines, which join places of the
 * same height, and a color for each band of height between them.
 *
 * Lines are at the odd heights: 1, 3, 5, and -1 in a ditch. On a slope, a line goes straight across
 * the tile (`contoursAcross`). Where two tiles meet at different heights, it goes along the edge
 * between them (`contoursAlong`), and at a high drop several lie on top of each other.
 *
 * Take a row of tiles from west to east: a slope from 0 up to 4, level ground at 4, and a drop
 * down to 0. The line for 1 crosses the slope at a quarter of its tile and the line for 3 at three
 * quarters. Both also run along the edge of the drop, and the ends of all pieces meet.
 */

import type { MapData, Position } from "./events.ts";
import { FULL_CIRCLE, TILE, center, fillTile } from "./paint.ts";
import { heightToward, slopeAt } from "./relief.ts";
import { TERRAIN, tileAt, tilesOn } from "./tiles.ts";

/**
 * How much height is between two lines. The map generator makes level ground only at even heights.
 * A line at such a height would have no clear place, so they are at odd ones.
 */
const INTERVAL = 2;
const LINE = "#33230f";
const STRENGTH = 0.8;
/**
 * One color for every 2 of height, from -4 to 12. They change at odd heights, where the lines are.
 */
const BANDS = [
  "#2a6f86",
  "#3f8f86",
  "#5d8f56",
  "#8fa453",
  "#c2b158",
  "#c9934c",
  "#b8703f",
  "#c08f78",
  "#d8c6bb",
] as const;
const LOWEST_BAND = -4;

type Point = readonly [x: number, y: number];
/**
 * Two numbers about an edge between tiles, which runs from north to south or from west to east.
 * They are the heights at its two ends, or two places on it, where 0 is its start and 1 its end.
 */
type Pair = readonly [start: number, end: number];

export interface Spot {
  readonly tile: Position;
  readonly height: number;
}

/**
 * A straight piece of a line. Its ends are in tiles: X = 1.25 is a quarter into the second tile.
 */
export interface Contour {
  readonly height: number;
  readonly from: Point;
  readonly to: Point;
}

function linesBetween(low: number, high: number): readonly number[] {
  const lines: number[] = [];
  for (let line = INTERVAL * Math.floor(low / INTERVAL) + 1; line < high; line += INTERVAL) {
    if (line > low) {
      lines.push(line);
    }
  }
  return lines;
}

function along([start, end]: Pair, at: number): number {
  return start + (end - start) * at;
}

/**
 * Finds where on an edge a line runs: where one of the two tiles is above it and the other below.
 *
 * Say `here` rises from 0 to 4 along the edge, and `there` is level at 0. The line for 1 starts at
 * 0.25, where `here` gets above it, and ends at 1. To find that, cut the edge wherever a tile
 * crosses the line. Nothing changes between two cuts, so the middle of each piece speaks for all of
 * it.
 *
 * Two slopes in opposite directions can give two such pieces with a gap between them. This returns
 * one that goes over the gap too.
 */
function partAt(line: number, here: Pair, there: Pair): Pair | null {
  const crossings = [here, there]
    .map(([start, end]) => (line - start) / (end - start))
    /*
     * For a level tile, this divided by 0. That is no error here, but gives infinity or `NaN`, and
     * neither gets through the filter.
     */
    .filter((at) => at > 0 && at < 1);
  const stops = [0, ...crossings, 1].toSorted((one, other) => one - other);
  const inside = stops.slice(1).flatMap((end, index) => {
    const start = stops[index] ?? 0;
    const middle = (start + end) / 2;
    return along(here, middle) > line === along(there, middle) > line ? [] : [start, end];
  });
  return inside.length === 0 ? null : [Math.min(...inside), Math.max(...inside)];
}

function contoursAcross(map: MapData, tile: Position): readonly Contour[] {
  const slope = slopeAt(map, tile);
  if (slope === undefined) {
    return [];
  }
  const { low, rise, up } = slope;
  const [x, y] = [tile[0] + 0.5, tile[1] + 0.5];
  return linesBetween(low, low + rise).map((height) => {
    // How far uphill from the middle of the tile, from -0.5 to 0.5
    const ahead = (height - low) / rise - 0.5;
    const [middleX, middleY] = [x + up.dx * ahead, y + up.dy * ahead];
    return {
      from: [middleX - Math.abs(up.dy) / 2, middleY - Math.abs(up.dx) / 2],
      height,
      to: [middleX + Math.abs(up.dy) / 2, middleY + Math.abs(up.dx) / 2],
    };
  });
}

/**
 * The heights along one side of a tile: west (-1) or east (1) with axis 0, north or south with 1.
 */
function heightsAt(map: MapData, tile: Position, axis: 0 | 1, side: -1 | 1): Pair | null {
  const [start, end] = [-1, 1].map((corner) =>
    axis === 0 ? heightToward(map, tile, side, corner) : heightToward(map, tile, corner, side),
  );
  return typeof start === "number" && typeof end === "number" ? [start, end] : null;
}

/**
 * The lines on the west (axis 0) or north (axis 1) side of a tile. The other two sides belong to
 * the next tiles.
 */
function contoursAlong(map: MapData, tile: Position, axis: 0 | 1): readonly Contour[] {
  const [x, y, level] = tile;
  const here = heightsAt(map, tile, axis, -1);
  const there = heightsAt(map, axis === 0 ? [x - 1, y, level] : [x, y - 1, level], axis, 1);
  if (here === null || there === null) {
    return [];
  }
  function point(at: number): Point {
    return axis === 0 ? [x, y + at] : [x + at, y];
  }
  const all = [...here, ...there];
  return linesBetween(Math.min(...all), Math.max(...all)).flatMap((height) => {
    const part = partAt(height, here, there);
    return part === null ? [] : [{ from: point(part[0]), height, to: point(part[1]) }];
  });
}

export function contoursOn(map: MapData, level: number): readonly Contour[] {
  const tiles = tilesOn(map, level);
  return [
    ...tiles.flatMap((tile) => contoursAcross(map, tile)),
    ...tiles.flatMap((tile) => contoursAlong(map, tile, 0)),
    ...tiles.flatMap((tile) => contoursAlong(map, tile, 1)),
  ];
}

/**
 * This is a flood fill (https://en.wikipedia.org/wiki/Flood_fill), as in the paint bucket of a
 * drawing program. From one tile, it takes all equally high neighbors, then theirs, and so on.
 *
 * `area` is the result and also the queue of tiles to go on from: the loop reaches what is added
 * while it runs. A tile that is taken is deleted from `left`, so none is taken twice.
 */
function takeArea(left: Map<string, Spot>, first: Spot): readonly Spot[] {
  const area = [first];
  left.delete(String(first.tile));
  for (const { tile } of area) {
    const [x, y, level] = tile;
    for (const beside of [
      [x - 1, y, level],
      [x + 1, y, level],
      [x, y - 1, level],
      [x, y + 1, level],
    ]) {
      const next = left.get(String(beside));
      if (next?.height === first.height) {
        left.delete(String(beside));
        area.push(next);
      }
    }
  }
  return area;
}

/**
 * Picks the free tile nearest to the average position. The average itself can be outside an area
 * that has a bend. Of equally near tiles, the one that `takeArea` found first counts.
 */
function middleOf(area: readonly Spot[], taken: ReadonlySet<string>): Spot | undefined {
  const middleX = area.reduce((sum, { tile }) => sum + tile[0], 0) / area.length;
  const middleY = area.reduce((sum, { tile }) => sum + tile[1], 0) / area.length;
  function distance({ tile: [x, y] }: Spot): number {
    return Math.hypot(x - middleX, y - middleY);
  }
  return area
    .filter(({ tile }) => !taken.has(String(tile)))
    .toSorted((one, other) => distance(one) - distance(other))[0];
}

/**
 * Finds one tile in each level area to write its height on. Areas at height 0 get none.
 *
 * Tiles are looked up as text, such as "4,7,0". A `Map` compares lists by identity, so it would not
 * find another list with the same numbers.
 */
export function spotHeights(map: MapData, level: number): readonly Spot[] {
  const taken = new Set(map.obstacles.flatMap(({ tiles }) => tiles.map(String)));
  const left = new Map<string, Spot>();
  for (const tile of tilesOn(map, level)) {
    const height = heightToward(map, tile, 0, 0) ?? 0;
    if (height !== 0 && slopeAt(map, tile) === undefined) {
      left.set(String(tile), { height, tile });
    }
  }
  const spots: Spot[] = [];
  // `takeArea` deletes its whole area, and this loop skips what is gone. So it sees each area once.
  for (const first of left.values()) {
    const spot = middleOf(takeArea(left, first), taken);
    if (spot !== undefined) {
      spots.push(spot);
    }
  }
  return spots;
}

function colorOf(height: number): string {
  const band = Math.round((height - LOWEST_BAND) / INTERVAL);
  return BANDS[Math.max(0, Math.min(BANDS.length - 1, band))] ?? BANDS[0];
}

function colorTile(context: CanvasRenderingContext2D, map: MapData, tile: Position): void {
  const slope = slopeAt(map, tile);
  if (slope === undefined) {
    fillTile(context, tile, colorOf(heightToward(map, tile, 0, 0) ?? 0), STRENGTH);
    return;
  }
  const { low, rise, up } = slope;
  const high = low + rise;
  const stops = [low, ...linesBetween(low, high), high];
  context.globalAlpha = STRENGTH;
  for (const [index, from] of stops.slice(0, -1).entries()) {
    const to = stops[index + 1] ?? high;
    const [start, end] = [(from - low) / rise, (to - low) / rise];
    const long = (end - start) * TILE;
    /*
     * `start` and `end` count from the low side, but rectangles from the west or north. If that is
     * the high side, turn them around.
     */
    const near = (up.dx + up.dy > 0 ? start : 1 - end) * TILE;
    const [left, top] = [tile[0] * TILE, tile[1] * TILE];
    context.fillStyle = colorOf((from + to) / 2);
    if (up.dx === 0) {
      context.fillRect(left, top + near, TILE, long);
    } else {
      context.fillRect(left + near, top, long, TILE);
    }
  }
  context.globalAlpha = 1;
}

export function colorHeights(context: CanvasRenderingContext2D, map: MapData, level: number): void {
  const passable = new Set(map.terrain.filter((kind) => kind.passable).map(({ letter }) => letter));
  for (const tile of tilesOn(map, level)) {
    if (passable.has(tileAt(map, tile)?.[TERRAIN] ?? "")) {
      colorTile(context, map, tile);
    }
  }
}

export function drawContours(context: CanvasRenderingContext2D, map: MapData, level: number): void {
  context.strokeStyle = LINE;
  context.lineWidth = 1.25;
  context.lineCap = "round";
  context.beginPath();
  for (const { from, to } of contoursOn(map, level)) {
    context.moveTo(from[0] * TILE, from[1] * TILE);
    context.lineTo(to[0] * TILE, to[1] * TILE);
  }
  context.stroke();
  context.font = "700 11px Bahnschrift, system-ui, sans-serif";
  context.textAlign = "center";
  context.textBaseline = "middle";
  for (const { tile, height } of spotHeights(map, level)) {
    const [x, y] = center(tile);
    context.fillStyle = "rgb(255 250 235 / 80%)";
    context.beginPath();
    context.arc(x, y, 9, 0, FULL_CIRCLE);
    context.fill();
    context.fillStyle = LINE;
    context.fillText(String(height).replace("-", "−"), x, y + 0.5);
  }
}
