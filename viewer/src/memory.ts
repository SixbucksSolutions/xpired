import type { MapData } from "./events.ts";
import { tileNumber } from "./paint.ts";
import type { Sight } from "./state.ts";

/** Forget where enemies were last seen if the side can see that nobody is there. */
export function forgetEmptyTiles({ lastSeen, tiles }: Sight, map: MapData): void {
  for (const [id, position] of lastSeen) {
    if (tiles.has(tileNumber(map, position))) {
      lastSeen.delete(id);
    }
  }
}
