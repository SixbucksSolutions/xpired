/** Draws the ground and everything that stands on it, apart from the units. */

import { sameTile } from "./command.ts";
import type { Scene } from "./draw.ts";
import type { Edge, MapData, Position } from "./events.ts";
import { BLOCKS, GROUND, PLAIN_BLOCK, WALLS } from "./looks.ts";
import { COLORS, FULL_CIRCLE, HIGH_COVER, TILE, center, tileNumber } from "./paint.ts";
import type { BattleState, Obstacle } from "./state.ts";

const HIGH = 8;
const WEST_EDGE = 0;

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
  context.beginPath();
  context.moveTo(x * TILE, y * TILE);
  if (axis === WEST_EDGE) {
    context.lineTo(x * TILE, (y + 1) * TILE);
  } else {
    context.lineTo((x + 1) * TILE, y * TILE);
  }
  context.stroke();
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

/** Name what stands on a tile and say how well it protects, or return nothing. */
function nameOf(state: BattleState, tile: Position): string {
  for (const { data } of state.obstacles.values()) {
    if (data.tiles.some((covered) => sameTile(covered, tile))) {
      return `${capitalized(data.kind)}, ${data.cover >= HIGH_COVER ? "high" : "low"} cover`;
    }
  }
  return "";
}

/** Name the building a tile belongs to, or return nothing. */
function buildingAt(map: MapData, tile: Position): string {
  const building = map.structures.find(({ tiles }) => tiles.some((own) => sameTile(own, tile)));
  return building?.name ?? "";
}

/** Say what is on a tile, what it is made of and which building it belongs to. */
export function describeTile(map: MapData, state: BattleState, tile: Position): string {
  const parts = [nameOf(state, tile), terrainOf(map, tile), buildingAt(map, tile)];
  return parts.filter((part) => part !== "").join(" · ");
}

export function drawObstacles(
  context: CanvasRenderingContext2D,
  { state }: Scene,
  level: number,
): void {
  for (const obstacle of state.obstacles.values()) {
    const { edge, tiles, hp } = obstacle.data;
    context.globalAlpha = 0.45 + (0.55 * obstacle.hp) / hp;
    if (edge !== null && edge[2] === level) {
      drawWall(context, obstacle, edge);
    }
    for (const tile of tiles.filter((covered) => covered[2] === level)) {
      drawBlock(context, obstacle, tile);
    }
  }
  context.globalAlpha = 1;
}
