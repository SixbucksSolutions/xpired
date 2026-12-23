"""What an explosion does to a map and to whoever stands on it. Nothing here changes anything.

The battle carries out what this works out. Bots and the viewer ask the same questions before
anybody throws, so they always know exactly what would happen.
"""

from collections.abc import Collection
from math import isqrt
from typing import NamedTuple

from xpired.battle_map import BattleMap
from xpired.events import Grenade
from xpired.map_data import DIRECTIONS, EXPLOSIONS, STOREY, Position, edge_beside

# What flying glass does to somebody, on top of the explosion that broke it.
GLASS_DAMAGE = 2


class Harm(NamedTuple):
    """What somebody loses in an explosion, and how much of that is because of glass."""

    damage: int
    glass: int


class Explosion(NamedTuple):
    """What an explosion reaches: people by its blast, people by glass, and obstacles."""

    damage: int
    blast: set[Position]
    glass: set[Position]
    obstacles: list[int]

    def harm(self, tile: Position) -> Harm:
        """Return what somebody on a tile loses."""
        glass = GLASS_DAMAGE if tile in self.glass else 0
        return Harm(self.damage * (tile in self.blast) + glass, glass)


def explosion_of(battle_map: BattleMap, center: Position, grenade: Grenade) -> Explosion:
    """Work out what a grenade does when it lands on a tile."""
    beside = _breakable_beside(battle_map, blast_tiles(battle_map, center, grenade.wall_blast))
    return Explosion(
        grenade.damage,
        blast_tiles(battle_map, center, grenade.blast),
        glass_tiles(
            battle_map, center, one_tile_farther(grenade.blast), beside, grenade.wall_damage
        ),
        beside,
    )


def blast_tiles(battle_map: BattleMap, center: Position, limit: int) -> set[Position]:
    """List the tiles an explosion reaches: on its own level and less than a storey away."""
    reach = isqrt(limit)
    tiles = battle_map.tiles
    height = tiles[center].middle
    return {
        tile
        for dy in range(-reach, reach + 1)
        for dx in range(-reach, reach + 1)
        if dx * dx + dy * dy <= limit
        and (tile := Position(center.x + dx, center.y + dy, center.level)) in tiles
        and abs(tiles[tile].middle - height) < STOREY
    }


def one_tile_farther(limit: int) -> int:
    """Return the squared distance that is one tile farther than another one, rounded down."""
    return limit + 1 + isqrt(4 * limit)


def glass_tiles(
    battle_map: BattleMap, center: Position, limit: int, damaged: Collection[int], amount: int
) -> set[Position]:
    """List the tiles that glass flies to when an explosion damages some obstacles.

    `limit` is the squared distance it flies. `amount` is what each obstacle loses, because
    nothing that this destroys can stop the glass.
    """
    panes = {obstacle for obstacle in damaged if battle_map.obstacles[obstacle].glass}
    if not panes:
        return set()
    gone = {obstacle for obstacle in damaged if battle_map.obstacle_hp[obstacle] <= amount}
    after = battle_map.sight.without(gone)
    return after.through_glass(center, limit, panes) & blast_tiles(battle_map, center, limit)


def _breakable_beside(battle_map: BattleMap, tiles: set[Position]) -> list[int]:
    """List everything beside some tiles that an explosion can damage, in order of ID.

    An open door is no barrier, but it still breaks. Its glass is out of the way and hits nobody.
    """
    edges = {edge_beside(tile, dx, dy) for tile in tiles for dx, dy in DIRECTIONS}
    barriers = (battle_map.barriers[edge] for edge in edges & battle_map.barriers.keys())
    found = {owner for barrier in barriers for owner in barrier.owners}
    found |= {
        door for door in battle_map.open_doors if not edges.isdisjoint(battle_map.edges_of[door])
    }
    return sorted(each for each in found if battle_map.obstacles[each].toughness <= EXPLOSIONS)
