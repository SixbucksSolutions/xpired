/** Brings down buildings, and marks those that are about to go. */

import type { Scene } from "./draw.ts";
import type { BuildingCollapsed, MapData, Position } from "./events.ts";
import { forgetEmptyTiles } from "./memory.ts";
import { COLORS, TILE } from "./paint.ts";
import type { BattleState } from "./state.ts";
import { positionOf } from "./tiles.ts";

/** Return the tiles of a building that go when it collapses, as text to compare them by. */
function tilesAbove(map: MapData, building: number): ReadonlySet<string> {
  const tiles = map.structures[building]?.tiles ?? [];
  return new Set(tiles.filter((tile) => tile[2] > 0).map(String));
}

/** Return a map without what a building had above the ground. Every building keeps its number. */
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

export function collapse(state: BattleState, { building, rubble }: BuildingCollapsed): void {
  const gone = tilesAbove(state.map, building);
  for (const id of state.map.structures[building]?.obstacles ?? []) {
    state.obstacles.delete(id);
  }
  for (const data of rubble) {
    state.obstacles.set(data.id, { data, hp: data.hp, isOpen: false });
  }
  function below(position: Position): Position {
    return gone.has(String(position)) ? [position[0], position[1], 0] : position;
  }
  // Whoever was up there is on the ground now. The sim engine says where, if anybody saw it.
  for (const unit of state.units.values()) {
    unit.position = below(unit.position);
  }
  for (const sight of Object.values(state.sight)) {
    for (const [id, position] of sight.lastSeen) {
      sight.lastSeen.set(id, below(position));
    }
    forgetEmptyTiles(sight, state.map);
  }
  state.map = withoutBuilding(state.map, building, gone);
  state.weakened.delete(building);
}

/** Hatch every building that is about to collapse, even in the dark, because both sides know. */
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
