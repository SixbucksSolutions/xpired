/** Draws walls, fences and doors, which stand on the edge between two tiles. */

import type { Edge } from "./events.ts";
import { WALLS } from "./looks.ts";
import { COLORS, TILE } from "./paint.ts";
import type { Obstacle } from "./state.ts";

const HIGH = 8;
export const WEST_EDGE = 0;

/** Draw an open door as a leaf that has swung away from its doorway. */
function drawOpenDoor(context: CanvasRenderingContext2D, [x, y, , axis]: Edge): void {
  const length = TILE * 0.7;
  const across = axis === WEST_EDGE;
  context.moveTo(x * TILE, y * TILE);
  context.lineTo(x * TILE + (across ? length : 0), y * TILE + (across ? 0 : length));
}

export function drawWall(
  context: CanvasRenderingContext2D,
  { data, isOpen }: Obstacle,
  edge: Edge,
): void {
  const [x, y, , axis] = edge;
  const high = data.height === HIGH;
  const [color, width] = WALLS.get(data.kind) ?? (high ? [COLORS.wall, 5] : [COLORS.low, 3]);
  context.strokeStyle = color;
  context.lineWidth = width;
  context.lineCap = high ? "square" : "butt";
  // Dots show that everybody can see through it.
  context.setLineDash(data.height === 0 ? [3, 3] : []);
  context.beginPath();
  if (isOpen) {
    drawOpenDoor(context, edge);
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
