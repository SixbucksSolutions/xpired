import type { MapData, Position, Tile } from "./events.ts";
import { tileNumber } from "./paint.ts";

export const TERRAIN = 3;
export const HEIGHT = 4;
export const UP = 5;
export const RISE = 6;

const lookups = new WeakMap<MapData, ReadonlyMap<number, Tile>>();

export function positionOf([x, y, level]: Tile): Position {
  return [x, y, level];
}

function lookupOf(map: MapData): ReadonlyMap<number, Tile> {
  const known = lookups.get(map);
  if (known !== undefined) {
    return known;
  }
  const lookup = new Map(map.tiles.map((tile) => [tileNumber(map, positionOf(tile)), tile]));
  lookups.set(map, lookup);
  return lookup;
}

export function tileAt(map: MapData, position: Position): Tile | undefined {
  const [x, y] = position;
  const inside = x >= 0 && x < map.width && y >= 0 && y < map.height;
  return inside ? lookupOf(map).get(tileNumber(map, position)) : undefined;
}

export function tilesOn(map: MapData, level: number): readonly Position[] {
  return map.tiles.filter((tile) => tile[2] === level).map((tile) => positionOf(tile));
}
