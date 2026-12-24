import type { MapData, Position, Tile } from "./events.ts";
import { tileNumber } from "./paint.ts";

/**
 * A tile is a short list and not an object: `[x, y, level, terrain, height, up, rise]`. These are
 * the places in it. `height` is that of the low side. `up` counts the directions north, east, south
 * and west from 0, and `rise` says how much higher the tile is on that side. The reasons are in
 * docs/adr/0004-map-format.md.
 */
export const TERRAIN = 3;
export const HEIGHT = 4;
export const UP = 5;
export const RISE = 6;

/**
 * The tiles of each map by their number, so that nobody has to search the list. It is made once for
 * each map, which works because a map never changes: a building that collapses gives a new one.
 *
 * A `WeakMap` finds things by the identity of an object, and does not keep that object alive. When
 * nothing else uses a map any more, its entry goes too.
 */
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
  /*
   * Without this, a place outside would get the number of another tile. On a map 25 wide, the
   * number 25 belongs to [0, 1, 0], and [25, 0, 0] would get it too.
   */
  const inside = x >= 0 && x < map.width && y >= 0 && y < map.height;
  return inside ? lookupOf(map).get(tileNumber(map, position)) : undefined;
}

export function tilesOn(map: MapData, level: number): readonly Position[] {
  return map.tiles.filter((tile) => tile[2] === level).map((tile) => positionOf(tile));
}
