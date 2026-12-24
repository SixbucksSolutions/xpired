/**
 * What all drawing on the map shares.
 *
 * A canvas is one flat picture. It remembers no shapes, only colored pixels, so nothing on it can
 * be moved or taken away. Whoever wants a change paints everything anew, and what comes later
 * covers what was there. The `context` holds the current color, line width and so on, and keeps
 * them for the next one who draws. That is why functions here set `globalAlpha`, which is how
 * opaque things are, back to 1, and `setLineDash` back to `[]`, which is a line without gaps.
 *
 * Nothing is drawn before `stroke` or `fill`. `beginPath`, `moveTo` and `lineTo` only say what the
 * shape is. Y grows downward, so north is up and has the smaller Y.
 */

import type { MapData, Position } from "./events.ts";

/**
 * One tile is this many map pixels wide and high. A map pixel is a unit of our own, and
 * `prepareCanvas` says how it becomes real ones.
 */
export const TILE = 30;
export const FULL_CIRCLE = Math.PI * 2;

export const COLORS = {
  aliens: "#b9e24b",
  soldiers: "#74b7ff",
  danger: "#ff6f4d",
  ink: "#0c1117",
  text: "#e8edf2",
  dark: "#111821",
  grass: "#22302a",
  indoors: "#33302f",
  roof: "#3d3a3a",
  grid: "rgb(255 255 255 / 4%)",
  wall: "#d8d3c8",
  window: "#7fc7d9",
  low: "#a39a87",
  ladder: "#d9b36c",
  stairs: "#cdb891",
  relief: "rgb(232 214 170 / 65%)",
} as const;

/**
 * Counts the tiles row by row, and level after level. The events name tiles by this number, so it
 * has to stay the same as in the sim engine.
 */
export function tileNumber(map: MapData, [x, y, level]: Position): number {
  return x + map.width * (y + map.height * level);
}

export function center([x, y]: Position): readonly [x: number, y: number] {
  return [(x + 0.5) * TILE, (y + 0.5) * TILE];
}

export function fillTile(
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

interface LabelColors {
  readonly text: string;
  readonly background: string;
}

function writeLabel(
  context: CanvasRenderingContext2D,
  text: string,
  tile: Position,
  colors: LabelColors,
): void {
  const [x, y] = center(tile);
  // `a` is how many real pixels a map pixel takes, as `prepareCanvas` has set it.
  const mapWidth = context.canvas.width / context.getTransform().a;
  context.font = "600 14px Bahnschrift, system-ui, sans-serif";
  context.textAlign = "center";
  context.textBaseline = "middle";
  /*
   * The label is one tile above its place, or below it in the top row. At the left and right side
   * of the map, it moves inward until all of it can be read.
   */
  const half = context.measureText(text).width / 2 + 6;
  const labelX = Math.min(Math.max(x, half), mapWidth - half);
  const labelY = y < TILE * 1.5 ? y + TILE : y - TILE;
  context.fillStyle = colors.background;
  context.beginPath();
  context.roundRect(labelX - half, labelY - 11, half * 2, 22, 4);
  context.fill();
  context.fillStyle = colors.text;
  context.fillText(text, labelX, labelY);
}

export function drawLabel(
  context: CanvasRenderingContext2D,
  text: string,
  tile: Position,
  color: string,
): void {
  writeLabel(context, text, tile, { background: "rgb(12 17 23 / 88%)", text: color });
}

export function drawWarning(context: CanvasRenderingContext2D, text: string, tile: Position): void {
  writeLabel(context, text, tile, { background: COLORS.danger, text: COLORS.ink });
}
