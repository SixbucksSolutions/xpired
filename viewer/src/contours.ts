/** Shows heights the way a walking map does: a line for every 2 of height, and colors between them. */

import type { MapData, Position } from "./events.ts";
import { FULL_CIRCLE, TILE, center, fillTile } from "./paint.ts";
import { heightToward, slopeAt, wayUp } from "./relief.ts";

/** Lines are at odd heights, so that level ground, which is mostly even, never lies on one. */
const INTERVAL = 2;
const LINE = "#33230f";
const STRENGTH = 0.8;
/** The colors from a ditch 4 deep up to a hill 12 high, one for each interval. */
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
/** The heights at both ends of an edge, or how far along it something starts and ends. */
type Pair = readonly [start: number, end: number];

export interface Spot {
  readonly tile: Position;
  readonly height: number;
}

export interface Contour {
  readonly height: number;
  readonly from: Point;
  readonly to: Point;
}

/** List the heights of the lines between two heights. */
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

/** Find the part of an edge where one side is above a line and the other is below it. */
function partAt(line: number, here: Pair, there: Pair): Pair | null {
  const crossings = [here, there]
    .map(([start, end]) => (line - start) / (end - start))
    .filter((at) => at > 0 && at < 1);
  const stops = [0, ...crossings, 1].toSorted((one, other) => one - other);
  const inside = stops.slice(1).flatMap((end, index) => {
    const start = stops[index] ?? 0;
    const middle = (start + end) / 2;
    return along(here, middle) > line === along(there, middle) > line ? [] : [start, end];
  });
  return inside.length === 0 ? null : [Math.min(...inside), Math.max(...inside)];
}

/** List the lines across a slope. */
function contoursAcross(map: MapData, tile: Position): readonly Contour[] {
  const slope = slopeAt(map, tile);
  const up = wayUp(map, tile);
  if (slope === undefined || up === undefined) {
    return [];
  }
  const [x, y] = [tile[0] + 0.5, tile[1] + 0.5];
  const low = heightToward(map, tile, -up.dx, -up.dy) ?? 0;
  return linesBetween(low, low + slope[4]).map((height) => {
    const ahead = (height - low) / slope[4] - 0.5;
    const [middleX, middleY] = [x + up.dx * ahead, y + up.dy * ahead];
    return {
      from: [middleX - Math.abs(up.dy) / 2, middleY - Math.abs(up.dx) / 2],
      height,
      to: [middleX + Math.abs(up.dy) / 2, middleY + Math.abs(up.dx) / 2],
    };
  });
}

/** Return the heights at both ends of one side of a tile. */
function heightsAt(map: MapData, tile: Position, axis: 0 | 1, side: -1 | 1): Pair | null {
  const [start, end] = [-1, 1].map((corner) =>
    axis === 0 ? heightToward(map, tile, side, corner) : heightToward(map, tile, corner, side),
  );
  return typeof start === "number" && typeof end === "number" ? [start, end] : null;
}

/** List the lines that run along the west (axis 0) or north (axis 1) edge of a tile. */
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

function tilesOn(map: MapData, level: number): readonly Position[] {
  const rows = map.levels[level]?.ground ?? [];
  return rows.flatMap((row, y) =>
    Array.from(row, (_letter, x): Position => [x, y, level]).filter(
      (tile) => heightToward(map, tile, 0, 0) !== null,
    ),
  );
}

export function contoursOn(map: MapData, level: number): readonly Contour[] {
  const tiles = tilesOn(map, level);
  return [
    ...tiles.flatMap((tile) => contoursAcross(map, tile)),
    ...tiles.flatMap((tile) => contoursAlong(map, tile, 0)),
    ...tiles.flatMap((tile) => contoursAlong(map, tile, 1)),
  ];
}

/** Take a tile and all others around it that are level and equally high out of the ones left. */
function takeArea(left: Map<string, Spot>, first: Spot): readonly Spot[] {
  const area = [first];
  left.delete(String(first.tile));
  // The list grows while the loop walks along it.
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

/** Return the tile closest to the middle of an area that nothing stands on. */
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

/** Pick a tile in every level area that is not at height 0, to write its height on. */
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

/** Color a tile by its height, in bands between the lines when it slopes. */
function colorTile(context: CanvasRenderingContext2D, map: MapData, tile: Position): void {
  const slope = slopeAt(map, tile);
  const up = wayUp(map, tile);
  if (slope === undefined || up === undefined) {
    fillTile(context, tile, colorOf(heightToward(map, tile, 0, 0) ?? 0), STRENGTH);
    return;
  }
  const low = heightToward(map, tile, -up.dx, -up.dy) ?? 0;
  const high = low + slope[4];
  const stops = [low, ...linesBetween(low, high), high];
  context.globalAlpha = STRENGTH;
  for (const [index, from] of stops.slice(0, -1).entries()) {
    const to = stops[index + 1] ?? high;
    const [start, end] = [(from - low) / slope[4], (to - low) / slope[4]];
    const long = (end - start) * TILE;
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

/** Color everything but water by its height. */
export function colorHeights(context: CanvasRenderingContext2D, map: MapData, level: number): void {
  const passable = new Set(map.terrain.filter((kind) => kind.passable).map(({ letter }) => letter));
  for (const tile of tilesOn(map, level)) {
    if (passable.has(map.levels[level]?.ground[tile[1]]?.[tile[0]] ?? "")) {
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
