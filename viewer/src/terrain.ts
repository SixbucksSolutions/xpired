/** Draws the ground and everything that stands on it, apart from the units. */

import { sameTile } from "./command.ts";
import type { Scene } from "./draw.ts";
import type { Edge, MapData, ObstacleData, Position } from "./events.ts";
import { BLOCKS, GROUND, PLAIN_BLOCK, WALLS } from "./looks.ts";
import { COLORS, FULL_CIRCLE, TILE, center, tileNumber } from "./paint.ts";
import type { BattleState, Obstacle } from "./state.ts";
import { describeCover, describeToughness } from "./words.ts";

const HIGH = 8;
const WEST_EDGE = 0;
/** How close to a wall somebody has to point to mean the wall, in tiles. */
const NEAR_WALL = 0.2;

/** The letter of a place without a tile. */
const NOTHING = " ";

function fillTile(
  context: CanvasRenderingContext2D,
  [x, y]: Position,
  color: string,
  strength = 1,
): void {
  context.globalAlpha = strength;
  context.fillStyle = color;
  context.fillRect(x * TILE, y * TILE, TILE, TILE);
  context.globalAlpha = 1;
}

/** Tint a tile for each side that can see it. */
function tintSight(context: CanvasRenderingContext2D, { map, state }: Scene, tile: Position): void {
  for (const side of ["soldiers", "aliens"] as const) {
    if (state.sight[side].tiles.has(tileNumber(map, tile))) {
      fillTile(context, tile, COLORS[side], 0.09);
    }
  }
}

/** Add lines that tell crops, water and fords apart from bare ground. */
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
  const { map, perspective } = scene;
  for (const tile of tilesOn(map, level)) {
    const [x, y] = tile;
    const ground = groundOf(map, tile);
    fillTile(context, tile, GROUND.get(ground) ?? COLORS.grass);
    drawTexture(context, tile, ground);
    if (perspective === "everything") {
      tintSight(context, scene, tile);
    }
    context.strokeStyle = COLORS.grid;
    context.lineWidth = 1;
    context.strokeRect(x * TILE + 0.5, y * TILE + 0.5, TILE - 1, TILE - 1);
  }
}

/** Return the tiles that decide whether a tile is in view. */
function tilesToSee(map: MapData, tile: Position): readonly Position[] {
  const [x, y, level] = tile;
  const letter = groundOf(map, tile);
  if (map.terrain.some((terrain) => terrain.letter === letter && terrain.passable)) {
    return [tile];
  }
  // Nobody can stand in water, so it is as clear as the ground beside it.
  const beside: readonly Position[] = [
    [x - 1, y, level],
    [x + 1, y, level],
    [x, y - 1, level],
    [x, y + 1, level],
  ];
  return beside.filter((near) => groundOf(map, near) !== NOTHING);
}

/** Dim what one side cannot see now, and hide most of what it has never seen. */
export function drawFog(context: CanvasRenderingContext2D, scene: Scene, level: number): void {
  const { map, state, perspective } = scene;
  if (perspective === "everything") {
    return;
  }
  const { explored, tiles } = state.sight[perspective];
  for (const tile of tilesOn(map, level)) {
    const numbers = tilesToSee(map, tile).map((near) => tileNumber(map, near));
    if (!numbers.some((number) => tiles.has(number))) {
      const known = numbers.some((number) => explored.has(number));
      fillTile(context, tile, COLORS.dark, known ? 0.55 : 0.85);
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
  // Dots show that everybody can see through it.
  context.setLineDash(data.height === 0 ? [3, 3] : []);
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

/** Say whether an obstacle is at a point on a level, which is measured in tiles. */
function isAt(
  { edge, tiles }: ObstacleData,
  [x, y]: readonly [x: number, y: number],
  level: number,
): boolean {
  if (edge === null) {
    return has(tiles, [Math.floor(x), Math.floor(y), level]);
  }
  const [left, top, on, axis] = edge;
  const [across, along] = axis === WEST_EDGE ? [x - left, y - top] : [y - top, x - left];
  return on === level && Math.abs(across) <= NEAR_WALL && along >= 0 && along < 1;
}

/** Say what is at a point, how well it protects and what breaks it, or return nothing. */
export function nameOf(
  state: BattleState,
  point: readonly [x: number, y: number],
  level: number,
): string {
  const found = [...state.obstacles.values()].filter(({ data }) => isAt(data, point, level));
  const data = (found.find(({ data: { edge } }) => edge !== null) ?? found[0])?.data;
  if (data === undefined) {
    return "";
  }
  const name = data.kind.charAt(0).toUpperCase() + data.kind.slice(1);
  return `${name}, ${describeCover(data.cover)}, ${describeToughness(data.toughness)}`;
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
