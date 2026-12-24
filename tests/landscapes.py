"""Generated maps with more hills and more floors than the map generator makes."""

from dataclasses import replace
from itertools import product
from math import isqrt

from helpers import with_tiles
from xpired.dice import Dice
from xpired.map_data import (
    DIRECTIONS,
    HIGH,
    STOREY,
    WEST_EDGE,
    Link,
    MapData,
    ObstacleData,
    Position,
    Structure,
    Tile,
)


def with_hills(data: MapData, seed: int = 1) -> MapData:
    """Raise the ground, and everything on it, into rolling hills up to 12 high.

    There are eight peaks, 6 to 12 high. Every tile farther away from one is 2 lower, and where
    hills meet, the highest one counts. A tile beside one that is exactly 2 higher becomes a slope.
    If there are several of those, it goes up toward the last one in the order north, east, south,
    west.
    """
    dice = Dice(seed, "map")
    peaks = [
        (dice.roll(0, data.width - 1), dice.roll(0, data.height - 1), dice.roll(3, 6) * 2)
        for _ in range(8)
    ]

    def hill(x: int, y: int) -> int:
        return max(0, *(top - 2 * isqrt((x - at) ** 2 + (y - to) ** 2) for at, to, top in peaks))

    def raised(tile: Tile) -> Tile:
        x, y = tile.x, tile.y
        higher = [
            up
            for up, (dx, dy) in enumerate(DIRECTIONS)
            if hill(x + dx, y + dy) == hill(x, y) + 2 and tile.level == 0
        ]
        up, rise = (higher[-1], 2) if higher else (0, 0)
        return tile._replace(height=tile.height + hill(x, y), up=up, rise=rise)

    return with_tiles(data, raised)


def _is_tall(building: Structure) -> bool:
    return any(tile.level > 1 for tile in building.tiles)


def _raised(copy: ObstacleData, tiles: set[Position]) -> ObstacleData:
    """Let a door on an upper floor swing there too. Without a floor beside it, it is a wall."""
    if copy.swings_into is None or copy.edge is None:
        return copy
    x, y, level, axis = copy.edge
    sides = Position(x, y, level), Position(x - (axis == WEST_EDGE), y - (axis != WEST_EDGE), level)
    space = next((tile for tile in sides if tile in tiles), None)
    return replace(copy, swings_into=space, starts_open=copy.starts_open if space else None)


def with_floors(data: MapData, extra: int = 2, seed: int = 1) -> MapData:
    """Build more floors on every roof, with the walls of the ground floor, holes and ladders.

    A building that already has several floors stays as it is.
    """
    dice = Dice(seed, "map")
    tall = {at for each in data.structures if _is_tall(each) for at in each.tiles}
    roof = [tile for tile in data.tiles if tile.level == 1 and tile.position not in tall]
    inside = [tile.position for tile in roof]
    holes = {(at.x, at.y) for at in inside if dice.roll(1, 25) == 1}
    floors = [
        tile._replace(level=1 + number, height=tile.height + STOREY * number)
        for number in range(1, extra + 1)
        for tile in roof
        if (tile.x, tile.y) not in holes
    ]
    walls = [
        (obstacle, obstacle.edge)
        for obstacle in data.obstacles
        if obstacle.edge
        and obstacle.edge.level == 0
        and obstacle.height == HIGH
        and Position(obstacle.edge.x, obstacle.edge.y, 1) in inside
    ]
    first = max(obstacle.id for obstacle in data.obstacles) + 1
    solid = {tile.position for tile in floors} | set(inside)
    # Each new wall, with the ID of the one below it on the ground floor.
    copies = [
        (wall.id, _raised(replace(wall, id=number, edge=edge._replace(level=level)), solid))
        for number, (level, (wall, edge)) in enumerate(product(range(1, extra + 1), walls), first)
    ]
    ladders = [
        Link(a=at._replace(level=level), b=at._replace(level=level + 1), kind="ladder", cost=4)
        for level in range(1, extra + 1)
        # Every twelfth tile has a ladder up. The first one is another tile on each level, so no two
        # ladders are on the same one.
        for at in inside[level::12]
        if (at.x, at.y) not in holes
    ]

    def taller(building: Structure) -> Structure:
        if _is_tall(building):
            return building
        above = [
            at._replace(level=level)
            for level in range(2, extra + 2)
            for at in building.tiles
            if at.level and (at.x, at.y) not in holes
        ]
        parts = [copy.id for below, copy in copies if below in building.obstacles]
        links = [
            number for number, link in enumerate(ladders, start=len(data.links)) if link.b in above
        ]
        return replace(
            building,
            tiles=(*building.tiles, *above),
            obstacles=(*building.obstacles, *parts),
            links=(*building.links, *links),
        )

    return replace(
        data,
        tiles=(*data.tiles, *floors),
        obstacles=(*data.obstacles, *(copy for _, copy in copies)),
        links=(*data.links, *ladders),
        structures=tuple(map(taller, data.structures)),
    )
