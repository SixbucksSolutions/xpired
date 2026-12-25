import type { Scene } from "./draw.ts";
import type { BuildingCollapsed, MapData } from "./events.ts";
import { COLORS, TILE } from "./paint.ts";
import type { BattleState } from "./state.ts";
import { positionOf } from "./tiles.ts";

/**
 * Returns a new map and never changes the old one, because `tiles.ts` counts on that. The building
 * stays in the list, but without tiles. Events name buildings by their place in the list, and that
 * would change for all later ones.
 */
function withoutBuilding(map: MapData, building: number, gone: ReadonlySet<string>): MapData {
  return {
    ...map,
    tiles: map.tiles.filter((tile) => !gone.has(String(positionOf(tile)))),
    links: map.links.filter((link) => !gone.has(String(link.a)) && !gone.has(String(link.b))),
    structures: map.structures.map((structure, index) =>
      index === building ? { ...structure, tiles: [] } : structure,
    ),
  };
}

/**
 * Takes down the upper floors of a building with its obstacles, ladders and stairs. Supports that
 * still stood come back as rubble, under the same IDs.
 *
 * Everybody inside dies, and events of their own say so. Each side forgets every enemy whom it last
 * saw in there, as the sim engine does. No event says that, because it would give away who died.
 */
export function collapse(state: BattleState, { building, rubble }: BuildingCollapsed): void {
  const tiles = state.map.structures[building]?.tiles ?? [];
  const gone = new Set(tiles.filter((tile) => tile[2] > 0).map(String));
  const inside = new Set(tiles.map(String));
  for (const id of state.map.structures[building]?.obstacles ?? []) {
    state.obstacles.delete(id);
  }
  for (const data of rubble) {
    state.obstacles.set(data.id, { data, hp: data.hp, isOpen: false });
  }
  for (const { lastSeen } of Object.values(state.sight)) {
    for (const [id, position] of lastSeen) {
      if (inside.has(String(position))) {
        lastSeen.delete(id);
      }
    }
  }
  state.map = withoutBuilding(state.map, building, gone);
  state.weakened.delete(building);
}

/**
 * Draws slanted lines over buildings that are about to collapse, also in the fog, because both
 * sides are told about them.
 */
export function drawWarnings(
  context: CanvasRenderingContext2D,
  { map, state }: Scene,
  level: number,
): void {
  context.strokeStyle = COLORS.danger;
  context.lineWidth = 2;
  context.lineCap = "butt";
  context.globalAlpha = 0.7;
  context.beginPath();
  for (const number of state.weakened.keys()) {
    for (const [x, y, on] of map.structures[number]?.tiles ?? []) {
      if (on === level) {
        const [left, top] = [x * TILE, y * TILE];
        context.moveTo(left, top + TILE / 2);
        context.lineTo(left + TILE / 2, top);
        context.moveTo(left + TILE / 2, top + TILE);
        context.lineTo(left + TILE, top + TILE / 2);
      }
    }
  }
  context.stroke();
  context.globalAlpha = 1;
}
