import type { Position } from "./events.ts";

/** How many map pixels one tile takes. */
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
} as const;

/** Return the middle of a tile in map pixels. */
export function center([x, y]: Position): readonly [x: number, y: number] {
  return [(x + 0.5) * TILE, (y + 0.5) * TILE];
}
