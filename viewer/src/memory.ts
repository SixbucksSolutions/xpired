import type { MapData } from "./events.ts";
import { tileNumber } from "./paint.ts";
import type { Sight } from "./state.ts";

export function forgetEmptyTiles({ lastSeen, tiles }: Sight, map: MapData): void {
  for (const [id, position] of lastSeen) {
    if (tiles.has(tileNumber(map, position))) {
      lastSeen.delete(id);
    }
  }
}
