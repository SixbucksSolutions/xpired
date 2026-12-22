/** Draws the ground and everything that stands on it, apart from the units. */

import { sameTile } from "./command.ts";
import { colorHeights, drawContours } from "./contours.ts";
import type { Scene } from "./draw.ts";
import type { Edge, MapData, ObstacleData, Position } from "./events.ts";
import { BLOCKS, GROUND, PLAIN_BLOCK, WALLS } from "./looks.ts";
import { COLORS, FULL_CIRCLE, TILE, center, fillTile, tileNumber } from "./paint.ts";
import { describeHeight, drawRelief } from "./relief.ts";
import type { BattleState, Obstacle } from "./state.ts";
import { describeCover, describeToughness } from "./words.ts";

const HIGH = 8;
const WEST_EDGE = 0;
/** How close to a wall somebody has to point to mean the wall, in tiles. */
const NEAR_WALL = 0.2;

/** The letter of a place without a tile. */
const NOTHING = " ";

/** Tint a tile for each side that can see it. */
function tintSight(context: CanvasRenderingContext2D, { map, state }: Scene, tile: Position): void {
  for (const side of ["soldiers", "aliens"] as const) {
    if (state.sight[side].tiles.has(tileNumber(map, tile))) {
      fillTile(context, tile, COLORS[side], 0.09);
    }
  }
}

/** Add lines that tell crops, water, fords and slow ground apart from the rest. */
function drawTexture(context: CanvasRenderingContext2D, [x, y]: Position, ground: string): void {
  const [left, top] = [x * TILE, y * TILE];
  context.fillStyle = "rgb(255 255 255 / 7%)";
  if (ground === ",") {
    for (const row of [5, 13, 21]) {
      context.fillRect(left, top + row, TILE, 3);
    }
  } else if (ground === "#") {
    context.fillRect(left, top + TILE / 2, TILE, 1);
    context.fillRect(left + TILE / 2, top, 1, TILE);
  } else if (ground === "m") {
    context.fillStyle = "rgb(0 0 0 / 25%)";
    context.fillRect(left + 5, top + 8, 9, 3);
    context.fillRect(left + 15, top + 18, 10, 3);
  } else if (ground === "%") {
    context.fillStyle = "rgb(255 255 255 / 18%)";
    context.fillRect(left + 3, top + 7, 14, 3);
    context.fillRect(left + 12, top + 16, 15, 3);
    context.fillRect(left + 5, top + 24, 10, 3);
  } else if (ground === "~") {
    context.fillRect(left + 4, top + 9, 12, 2);
    context.fillRect(left + 14, top + 20, 12, 2);
  } else if (ground === ";") {
    context.fillStyle = "#2f6f8f";
    context.beginPath();
    context.arc(left + TILE / 2, top + TILE / 2, 5, 0, FULL_CIRCLE);
    context.fill();
  } else if (ground === ":") {
    for (const [dx, dy] of [
      [8, 8],
      [21, 12],
      [11, 22],
    ] as const) {
      context.fillStyle = "rgb(255 255 255 / 22%)";
      context.beginPath();
      context.arc(left + dx, top + dy, 4, 0, FULL_CIRCLE);
      context.fill();
    }
  }
}

/** Return the letter of what a tile is made of. */
function groundOf({ levels }: MapData, [x, y, level]: Position): string {
  return levels[level]?.ground[y]?.[x] ?? NOTHING;
}

/** Return every tile to draw on a level. Water counts, though nobody can stand on it. */
function tilesOn(map: MapData, level: number): readonly Position[] {
  const rows = map.levels[level]?.ground ?? [];
  return rows
    .flatMap((row, y) => Array.from(row, (_letter, x): Position => [x, y, level]))
    .filter((tile) => groundOf(map, tile) !== NOTHING);
}

export function drawTiles(context: CanvasRenderingContext2D, scene: Scene, level: number): void {
  const { map, perspective, heights } = scene;
  for (const tile of tilesOn(map, level)) {
    const [x, y] = tile;
    const ground = groundOf(map, tile);
    fillTile(context, tile, GROUND.get(ground) ?? COLORS.grass);
    drawTexture(context, tile, ground);
    if (perspective === "everything" && !heights) {
      tintSight(context, scene, tile);
    }
    context.strokeStyle = COLORS.grid;
    context.lineWidth = 1;
    context.strokeRect(x * TILE + 0.5, y * TILE + 0.5, TILE - 1, TILE - 1);
  }
  if (heights) {
    colorHeights(context, map, level);
    drawContours(context, map, level);
  }
  drawRelief(context, map, level);
}

/** Dim what one side cannot see now, and hide most of what it has never seen. */
export function drawFog(context: CanvasRenderingContext2D, scene: Scene, level: number): void {
  const { map, state, perspective } = scene;
  if (perspective === "everything") {
    return;
  }
  const { explored, tiles } = state.sight[perspective];
  for (const tile of tilesOn(map, level)) {
    const number = tileNumber(map, tile);
    if (!tiles.has(number)) {
      fillTile(context, tile, COLORS.dark, explored.has(number) ? 0.55 : 0.85);
    }
  }
}

export function drawLadders(context: CanvasRenderingContext2D, { map, level }: Scene): void {
  context.strokeStyle = COLORS.ladder;
  context.lineWidth = 2;
  for (const link of map.links) {
    for (const end of [link.a, link.b]) {
      if (end[2] === level) {
        const [x, y] = center(end);
        context.beginPath();
        for (const rail of [-5, 5]) {
          context.moveTo(x + rail, y - 10);
          context.lineTo(x + rail, y + 10);
        }
        for (const rung of [-6, 0, 6]) {
          context.moveTo(x - 5, y + rung);
          context.lineTo(x + 5, y + rung);
        }
        context.stroke();
      }
    }
  }
}

function has(tiles: readonly Position[], wanted: Position): boolean {
  return tiles.some((tile) => sameTile(tile, wanted));
}

type Box = readonly [left: number, top: number, width: number, height: number];

/** A place on the map, measured in tiles. */
export type Point = readonly [x: number, y: number];

/** Return what to fill between the tiles of an obstacle. Each tile is drawn `size` wide. */
export function gapsBetween(tiles: readonly Position[], size: number): readonly Box[] {
  return tiles.flatMap((tile) => {
    const [column, row, level] = tile;
    const [x, y] = center(tile);
    const right = has(tiles, [column + 1, row, level]);
    const below = has(tiles, [column, row + 1, level]);
    const boxes: Box[] = [];
    if (right) {
      boxes.push([x, y - size / 2, TILE, size]);
    }
    if (below) {
      boxes.push([x - size / 2, y, size, TILE]);
    }
    if (right && below && has(tiles, [column + 1, row + 1, level])) {
      boxes.push([x, y, TILE, TILE]);
    }
    return boxes;
  });
}

/** Draw something that stands on tiles as one shape. */
function drawBlock(context: CanvasRenderingContext2D, { data }: Obstacle): void {
  const { color, round, size } = BLOCKS.get(data.kind) ?? PLAIN_BLOCK;
  const half = (TILE * size) / 2;
  context.fillStyle = color;
  context.beginPath();
  for (const tile of data.tiles) {
    const [x, y] = center(tile);
    if (round === true) {
      context.moveTo(x + half, y);
      context.arc(x, y, half, 0, FULL_CIRCLE);
    } else {
      context.roundRect(x - half, y - half, half * 2, half * 2, 3);
    }
  }
  for (const box of gapsBetween(data.tiles, half * 2)) {
    context.rect(...box);
  }
  // One fill for the whole shape, so that a damaged one does not show where its parts overlap.
  context.fill();
}

function drawWall(
  context: CanvasRenderingContext2D,
  { data }: Obstacle,
  [x, y, , axis]: Edge,
): void {
  const high = data.height === HIGH;
  const [color, width] = WALLS.get(data.kind) ?? (high ? [COLORS.wall, 5] : [COLORS.low, 3]);
  context.strokeStyle = color;
  context.lineWidth = width;
  context.lineCap = high ? "square" : "butt";
  // Dots show that everybody can see through it. Glass is a thin solid line instead.
  context.setLineDash(data.height === 0 && !data.glass ? [3, 3] : []);
  context.beginPath();
  context.moveTo(x * TILE, y * TILE);
  if (axis === WEST_EDGE) {
    context.lineTo(x * TILE, (y + 1) * TILE);
  } else {
    context.lineTo((x + 1) * TILE, y * TILE);
  }
  context.stroke();
  context.setLineDash([]);
}

function capitalized(name: string): string {
  return name.charAt(0).toUpperCase() + name.slice(1);
}

/** Name what a tile is made of and say what is special about it, or return nothing. */
export function terrainOf(map: MapData, tile: Position): string {
  const letter = groundOf(map, tile);
  const terrain = map.terrain.find((kind) => kind.letter === letter);
  if (terrain === undefined) {
    return "";
  }
  const name = capitalized(terrain.name);
  if (!terrain.passable) {
    return `${name}, nobody can stand here`;
  }
  return terrain.cost > 0 ? `${name}, slow to cross` : name;
}

/** Say whether an obstacle is at a point on a level. */
function isAt({ edge, tiles }: ObstacleData, [x, y]: Point, level: number): boolean {
  if (edge === null) {
    return has(tiles, [Math.floor(x), Math.floor(y), level]);
  }
  const [left, top, on, axis] = edge;
  const [across, along] = axis === WEST_EDGE ? [x - left, y - top] : [y - top, x - left];
  return on === level && Math.abs(across) <= NEAR_WALL && along >= 0 && along < 1;
}

/** Say what is at a point, how well it protects and what breaks it, or return nothing. */
export function nameOf(state: BattleState, point: Point, level: number): string {
  const found = [...state.obstacles.values()].filter(({ data }) => isAt(data, point, level));
  const data = (found.find(({ data: { edge } }) => edge !== null) ?? found[0])?.data;
  if (data === undefined) {
    return "";
  }
  const breaks =
    data.glass && data.height === 0
      ? "any shot through it breaks it"
      : describeToughness(data.toughness);
  return `${capitalized(data.kind)}, ${describeCover(data.cover)}, ${breaks}`;
}

/** Name the building a tile belongs to, or return nothing. */
function buildingAt(map: MapData, tile: Position): string {
  const building = map.structures.find(({ tiles }) => tiles.some((own) => sameTile(own, tile)));
  return building?.name ?? "";
}

/** Say what is at a point, what the ground is made of, how high it is and what building it is. */
export function describePlace(
  map: MapData,
  state: BattleState,
  point: Point,
  level: number,
): string {
  const tile: Position = [Math.floor(point[0]), Math.floor(point[1]), level];
  const parts = [
    nameOf(state, point, level),
    terrainOf(map, tile),
    describeHeight(map, tile),
    buildingAt(map, tile),
  ];
  return parts.filter((part) => part !== "").join(" · ");
}

export function drawObstacles(
  context: CanvasRenderingContext2D,
  { state }: Scene,
  level: number,
): void {
  for (const obstacle of state.obstacles.values()) {
    const { edge, tiles, hp } = obstacle.data;
    // What nothing can break has no hp at all.
    context.globalAlpha = hp === 0 ? 1 : 0.45 + (0.55 * obstacle.hp) / hp;
    if (edge !== null && edge[2] === level) {
      drawWall(context, obstacle, edge);
    }
    if (tiles.some((covered) => covered[2] === level)) {
      drawBlock(context, obstacle);
    }
  }
  context.globalAlpha = 1;
}
