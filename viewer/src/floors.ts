/** Names the floors of a map, and draws its stairs. */

import type { MapData } from "./events.ts";
import { COLORS, TILE, center } from "./paint.ts";
import { slopeAt } from "./relief.ts";
import { TERRAIN, tileAt, tilesOn } from "./tiles.ts";

/** The letter of what stairs are made of. */
const STAIRS = "/";

/** Where the steps of a stair are, counted from the middle of its tile toward the top. */
const TREADS = [-0.4, -0.2, 0, 0.2, 0.4] as const;

/** How wide a stair is drawn at its low end and how much wider at its high end, in tiles. */
const NARROW = 0.4;
const WIDER = 0.4;

function ordinal(number: number): string {
  const endings = ["th", "st", "nd", "rd"];
  return `${number}${endings[number] ?? "th"}`;
}

/** Name every level of a map from the ground up. The highest one has nothing but roofs. */
export function floorNames(map: MapData): readonly string[] {
  const top = Math.max(0, ...map.tiles.map((tile) => tile[2]));
  return Array.from({ length: top + 1 }, (_value, level) => {
    if (level === 0) {
      return "Ground";
    }
    return level === top ? "Roof" : `${ordinal(level)} floor`;
  });
}

/** Draw steps that get wider toward the top, and an arrow that points up. */
export function drawStairs(context: CanvasRenderingContext2D, map: MapData, level: number): void {
  context.strokeStyle = COLORS.stairs;
  context.lineCap = "butt";
  for (const tile of tilesOn(map, level)) {
    const up = slopeAt(map, tile)?.up;
    if (up !== undefined && tileAt(map, tile)?.[TERRAIN] === STAIRS) {
      const [x, y] = center(tile);
      const { dx, dy } = up;
      context.lineWidth = 2;
      context.beginPath();
      for (const along of TREADS) {
        const half = ((NARROW + WIDER * (along + 0.5)) * TILE) / 2;
        const [stepX, stepY] = [x + dx * along * TILE, y + dy * along * TILE];
        context.moveTo(stepX - dy * half, stepY - dx * half);
        context.lineTo(stepX + dy * half, stepY + dx * half);
      }
      context.stroke();
      context.lineWidth = 1.5;
      context.beginPath();
      context.moveTo(x - dx * 11, y - dy * 11);
      context.lineTo(x + dx * 11, y + dy * 11);
      for (const side of [-5, 5]) {
        context.moveTo(x + dx * 11, y + dy * 11);
        context.lineTo(x + dx * 5 - dy * side, y + dy * 5 - dx * side);
      }
      context.stroke();
    }
  }
}
