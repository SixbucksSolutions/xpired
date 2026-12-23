/** Draws walls, fences and doors, which stand on the edge between two tiles. */

import type { Edge, ObstacleData, Rules } from "./events.ts";
import { WALLS } from "./looks.ts";
import { COLORS, TILE } from "./paint.ts";
import type { Obstacle } from "./state.ts";

export const WEST_EDGE = 0;

/** Return the direction a door swings to when it opens, or null for everything else. */
export function swingOf({
  edge,
  swings_into: space,
}: Pick<ObstacleData, "edge" | "swings_into">): "north" | "east" | "south" | "west" | null {
  if (edge === null || space === null) {
    return null;
  }
  const [x, y, , axis] = edge;
  if (axis === WEST_EDGE) {
    return space[0] === x ? "east" : "west";
  }
  return space[1] === y ? "south" : "north";
}

/** Draw an open door as a leaf that has swung into a tile, at an angle to all walls. */
function drawOpenDoor(
  context: CanvasRenderingContext2D,
  [x, y, , axis]: Edge,
  swing: ReturnType<typeof swingOf>,
): void {
  const back = swing === "north" || swing === "west";
  const [across, along] = [(back ? -0.6 : 0.6) * TILE, 0.35 * TILE];
  const [dx, dy] = axis === WEST_EDGE ? [across, along] : [along, across];
  context.moveTo(x * TILE, y * TILE);
  context.lineTo(x * TILE + dx, y * TILE + dy);
}

export function drawWall(
  context: CanvasRenderingContext2D,
  { data, isOpen }: Obstacle,
  edge: Edge,
  rules: Rules,
): void {
  const [x, y, , axis] = edge;
  const high = data.cover >= rules.high_cover;
  const [color, width] = WALLS.get(data.kind) ?? (high ? [COLORS.wall, 5] : [COLORS.low, 3]);
  context.strokeStyle = color;
  context.lineWidth = width;
  context.lineCap = high ? "square" : "butt";
  // Dots show that everybody can see through it. Glass is a thin solid line instead.
  context.setLineDash(data.height === 0 && !data.glass ? [3, 3] : []);
  context.beginPath();
  if (isOpen) {
    drawOpenDoor(context, edge, swingOf(data));
    context.stroke();
    return;
  }
  context.moveTo(x * TILE, y * TILE);
  if (axis === WEST_EDGE) {
    context.lineTo(x * TILE, (y + 1) * TILE);
  } else {
    context.lineTo((x + 1) * TILE, y * TILE);
  }
  context.stroke();
  context.setLineDash([]);
}
