/** Draws the ground and everything that stands on it, apart from the units. */

import { sameTile } from "./command.ts";
import type { Scene } from "./draw.ts";
import type { MapData, Position } from "./events.ts";
import { BLOCKS, GROUND, PLAIN_BLOCK, WALLS } from "./looks.ts";
import { COLORS, FULL_CIRCLE, TILE, center, tileNumber } from "./paint.ts";
import type { BattleState, Obstacle } from "./state.ts";

const HIGH = 8;
const WEST_EDGE = 0;

const WATER = "~";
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
  } else if (ground === WATER) {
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

/** Return every tile to draw on a level. Water counts, though nobody can stand on it. */
function tilesOn(map: MapData, level: number): readonly Position[] {
  if (level > 0) {
    return map.floors.filter((tile) => tile[2] === level);
  }
  return map.ground.flatMap((row, y) => Array.from(row, (_letter, x): Position => [x, y, 0]));
}

export function drawTiles(context: CanvasRenderingContext2D, scene: Scene, level: number): void {
  const { map, perspective } = scene;
  for (const tile of tilesOn(map, level)) {
    const [x, y] = tile;
    const ground = map.ground[y]?.[x] ?? ".";
    fillTile(context, tile, level > 0 ? COLORS.roof : (GROUND.get(ground) ?? COLORS.grass));
    if (level === 0) {
      drawTexture(context, tile, ground);
    }
    if (perspective === "everything") {
      tintSight(context, scene, tile);
    }
    context.strokeStyle = COLORS.grid;
    context.lineWidth = 1;
    context.strokeRect(x * TILE + 0.5, y * TILE + 0.5, TILE - 1, TILE - 1);
  }
}

/** Return the tiles that decide whether a tile is in view. */
function tilesToSee({ ground }: MapData, tile: Position): readonly Position[] {
  const [x, y, level] = tile;
  if (level > 0 || ground[y]?.[x] !== WATER) {
    return [tile];
  }
  // Nobody can stand in water, so it is as clear as the ground beside it.
  const beside: readonly Position[] = [
    [x - 1, y, level],
    [x + 1, y, level],
    [x, y - 1, level],
    [x, y + 1, level],
  ];
  return beside.filter(([column, row]) => ground[row]?.[column] !== undefined);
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

function drawBlock(context: CanvasRenderingContext2D, { data }: Obstacle, tile: Position): void {
  const [x, y] = center(tile);
  const { color, round, size } = BLOCKS.get(data.kind) ?? PLAIN_BLOCK;
  const half = (TILE * size) / 2;
  context.fillStyle = color;
  context.beginPath();
  if (round === true) {
    context.arc(x, y, half, 0, FULL_CIRCLE);
  } else {
    context.roundRect(x - half, y - half, half * 2, half * 2, 3);
  }
  context.fill();
}

function drawWall(context: CanvasRenderingContext2D, { data }: Obstacle): void {
  const high = data.height === HIGH;
  const [color, width] = WALLS.get(data.kind) ?? (high ? [COLORS.wall, 5] : [COLORS.low, 3]);
  context.strokeStyle = color;
  context.lineWidth = width;
  context.lineCap = high ? "square" : "butt";
  context.beginPath();
  for (const [x, y, , axis] of data.edges) {
    context.moveTo(x * TILE, y * TILE);
    if (axis === WEST_EDGE) {
      context.lineTo(x * TILE, (y + 1) * TILE);
    } else {
      context.lineTo((x + 1) * TILE, y * TILE);
    }
  }
  context.stroke();
}

/** Name what stands on a tile and say how well it protects, or return nothing. */
export function nameOf(state: BattleState, tile: Position): string {
  for (const { data } of state.obstacles.values()) {
    if (data.tile !== null && sameTile(data.tile, tile)) {
      const name = data.kind.charAt(0).toUpperCase() + data.kind.slice(1);
      return `${name}, ${data.height === HIGH ? "high" : "low"} cover`;
    }
  }
  return "";
}

export function drawObstacles(
  context: CanvasRenderingContext2D,
  { state }: Scene,
  level: number,
): void {
  for (const obstacle of state.obstacles.values()) {
    if (obstacle.data.edges[0]?.[2] === level) {
      context.globalAlpha = 0.45 + (0.55 * obstacle.hp) / obstacle.data.hp;
      if (obstacle.data.tile === null) {
        drawWall(context, obstacle);
      } else {
        drawBlock(context, obstacle, obstacle.data.tile);
      }
    }
  }
  context.globalAlpha = 1;
}
