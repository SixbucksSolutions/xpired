import { sameTile } from "./command.ts";
import { colorHeights, drawContours } from "./contours.ts";
import type { Scene } from "./draw.ts";
import type { MapData, ObstacleData, Position } from "./events.ts";
import { drawStairs } from "./floors.ts";
import { BLOCKS, GROUND, PLAIN_BLOCK } from "./looks.ts";
import { COLORS, FULL_CIRCLE, TILE, center, fillTile, tileNumber } from "./paint.ts";
import { describeHeight, drawRelief } from "./relief.ts";
import type { BattleState, Obstacle } from "./state.ts";
import { TERRAIN, tileAt, tilesOn } from "./tiles.ts";
import { WEST_EDGE, drawWall, swingOf } from "./walls.ts";
import { buildingAt, describeCover, describeToughness } from "./words.ts";

/** Whoever points this close to a wall, in tiles, means the wall and not the tile beside it. */
const NEAR_WALL = 0.2;

function tintSight(context: CanvasRenderingContext2D, { map, state }: Scene, tile: Position): void {
  for (const side of ["soldiers", "aliens"] as const) {
    if (state.sight[side].tiles.has(tileNumber(map, tile))) {
      fillTile(context, tile, COLORS[side], 0.09);
    }
  }
}

/**
 * Adds lines and dots to some kinds of ground: crops, pavement, mud, deep snow, water, creek and
 * ford, in this order. `src/xpired/drawing.py` says what every letter means.
 */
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

function groundOf(map: MapData, tile: Position): string {
  return tileAt(map, tile)?.[TERRAIN] ?? "";
}

export function drawTiles(context: CanvasRenderingContext2D, scene: Scene, level: number): void {
  const { map, perspective, heights, state } = scene;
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
    /*
     * A line is painted half to each side of its place. Moved inward by half its width, it stays
     * inside its own tile.
     */
    context.strokeRect(x * TILE + 0.5, y * TILE + 0.5, TILE - 1, TILE - 1);
  }
  if (heights) {
    colorHeights(context, map, level);
    drawContours(context, map, level);
  }
  drawStairs(context, map, level);
  drawRelief(context, map, level, state.rules);
}

/** Darkens what the side does not see now, and even more what it has never seen. */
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
  for (const link of map.links.filter(({ kind }) => kind === "ladder")) {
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

/** A place on the map in tiles, with a fraction: [2.5, 3.5] is the middle of the tile [2, 3]. */
export type Point = readonly [x: number, y: number];

/**
 * An obstacle such as a truck stands on several tiles, and each is drawn as a block a bit smaller
 * than its tile. This returns the boxes that join these blocks into one shape, in map pixels.
 *
 * Each tile gets a bridge from its middle to the middle of the next one in the east, and the same
 * to the south. Four tiles in a square still leave a hole where they all meet, and the third box
 * closes it.
 */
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
  /*
   * All parts go into one shape, which is filled once. Filled one by one, the parts of something
   * half transparent would show where they overlap.
   */
  for (const box of gapsBetween(data.tiles, half * 2)) {
    context.rect(...box);
  }
  context.fill();
}

function capitalized(name: string): string {
  return name.charAt(0).toUpperCase() + name.slice(1);
}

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

/**
 * Whether a place is on an obstacle, or near enough to one on an edge: `across` is how far it is
 * from the line of the edge, and `along` how far from its start. `walls.ts` says what an edge is.
 */
function isAt({ edge, tiles }: ObstacleData, [x, y]: Point, level: number): boolean {
  if (edge === null) {
    return has(tiles, [Math.floor(x), Math.floor(y), level]);
  }
  const [left, top, on, axis] = edge;
  const [across, along] = axis === WEST_EDGE ? [x - left, y - top] : [y - top, x - left];
  return on === level && Math.abs(across) <= NEAR_WALL && along >= 0 && along < 1;
}

function describeBreaking({ glass, height, toughness }: ObstacleData): string {
  return glass && height === 0 ? "any shot through it breaks it" : describeToughness(toughness);
}

function describeSwing({ data, isOpen }: Obstacle): readonly string[] {
  const swing = swingOf(data);
  if (swing === null) {
    return [];
  }
  return isOpen ? [`open to the ${swing}`] : ["closed", `opens to the ${swing}`];
}

export function nameOf(state: BattleState, point: Point, level: number): string {
  const found = [...state.obstacles.values()].filter(({ data }) => isAt(data, point, level));
  // A wall counts before something that stands on the tile beside it.
  const obstacle = found.find(({ data: { edge } }) => edge !== null) ?? found[0];
  if (obstacle === undefined) {
    return "";
  }
  const { data, isOpen } = obstacle;
  const parts = [
    capitalized(data.kind),
    ...describeSwing(obstacle),
    describeCover(state.rules, isOpen ? 0 : data.cover),
    describeBreaking(data),
  ];
  return parts.join(", ");
}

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
    buildingAt(state, tile),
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
    /*
     * The more damage an obstacle has, the more transparent it is. `hp` is what it started with,
     * and is 0 for what nothing can break, such as a boulder.
     */
    context.globalAlpha = hp === 0 ? 1 : 0.45 + (0.55 * obstacle.hp) / hp;
    if (edge !== null && edge[2] === level) {
      drawWall(context, obstacle, edge, state.rules);
    }
    if (tiles.some((covered) => covered[2] === level)) {
      drawBlock(context, obstacle);
    }
  }
  context.globalAlpha = 1;
}
