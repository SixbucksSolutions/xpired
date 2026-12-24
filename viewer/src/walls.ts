/**
 * Draws what stands on the edge between two tiles, such as walls, windows and doors.
 *
 * An edge is `[x, y, level, axis]`. Axis 0 is the west side of the tile at X and Y, and axis 1 its
 * north side. The other two sides need no axis: the east side of a tile is the west side of the
 * next one. So every edge has exactly one name.
 */

import type { Edge, ObstacleData, Rules } from "./events.ts";
import { WALLS } from "./looks.ts";
import { COLORS, TILE } from "./paint.ts";
import type { Obstacle } from "./state.ts";

export const WEST_EDGE = 0;

/**
 * Says to which side a door opens. It moves through one of the two tiles at its edge: the one that
 * the edge is named after, which is to the east or south, or the other one.
 */
export function swingOf({
  edge,
  swings_into: space,
}: Pick<ObstacleData, "edge" | "swings_into">): "north" | "east" | "south" | "west" | null {
  if (edge === null || space === null) {
    return null;
  }
  // The empty place between the commas skips the level.
  const [x, y, , axis] = edge;
  if (axis === WEST_EDGE) {
    return space[0] === x ? "east" : "west";
  }
  return space[1] === y ? "south" : "north";
}

/**
 * Draws a door that stands open: from one end of its edge into the tile that it opens to. The angle
 * tells it apart from a wall.
 */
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
  /*
   * Something with a height of 0 can be seen through. It is dotted, such as a wire fence, but glass
   * is a thin line without gaps.
   */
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
