/** Finds the tiles of a map by where they are. */

import type { MapData, Position, Tile } from "./events.ts";
import { tileNumber } from "./paint.ts";

/** Where in a tile to find what it is made of, how high its low side is, and how it slopes. */
export const TERRAIN = 3;
export const HEIGHT = 4;
export const UP = 5;
export const RISE = 6;

/** The tiles of every map that was asked about, by number. A map itself never changes. */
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

/** Return the tile at a position, or undefined if there is nothing. */
export function tileAt(map: MapData, position: Position): Tile | undefined {
  const [x, y] = position;
  // A place outside the map would have the number of a tile inside it.
  const inside = x >= 0 && x < map.width && y >= 0 && y < map.height;
  return inside ? lookupOf(map).get(tileNumber(map, position)) : undefined;
}

export function tilesOn(map: MapData, level: number): readonly Position[] {
  return map.tiles.filter((tile) => tile[2] === level).map((tile) => positionOf(tile));
}
