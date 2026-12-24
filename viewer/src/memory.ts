import type { MapData } from "./events.ts";
import { tileNumber } from "./paint.ts";
import type { Sight } from "./state.ts";

/**
 * An enemy in view has no entry in `lastSeen`. So if a side sees the tile of an entry, that enemy
 * is not there any more.
 */
export function forgetEmptyTiles({ lastSeen, tiles }: Sight, map: MapData): void {
  for (const [id, position] of lastSeen) {
    if (tiles.has(tileNumber(map, position))) {
      lastSeen.delete(id);
    }
  }
}
