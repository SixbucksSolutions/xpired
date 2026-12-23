"""Generated maps with hills or more floors, until the map generator can make them itself."""

from dataclasses import replace
from itertools import product
from math import isqrt

from xpired.dice import Dice
from xpired.map_data import (
    DIRECTIONS,
    HIGH,
    NOTHING,
    STOREY,
    Level,
    Link,
    MapData,
    Position,
    Slope,
    Structure,
    positions,
)


def with_hills(data: MapData, seed: int = 1) -> MapData:
    """Raise the ground, and everything on it, into rolling hills up to 12 high."""
    dice = Dice(seed)
    peaks = [
        (dice.roll(0, data.width - 1), dice.roll(0, data.height - 1), dice.roll(3, 6) * 2)
        for _ in range(8)
    ]

    def hill(x: int, y: int) -> int:
        return max(0, *(top - 2 * isqrt((x - at) ** 2 + (y - to) ** 2) for at, to, top in peaks))

    slopes = {
        (x, y): Slope(x, y, 0, up, 2)
        for y in range(data.height)
        for x in range(data.width)
        for up, (dx, dy) in enumerate(DIRECTIONS)
        if hill(x + dx, y + dy) == hill(x, y) + 2
    }
    levels = tuple(
        replace(
            level,
            heights=tuple(
                tuple(
                    height + hill(x, y) if letter != NOTHING else 0
                    for x, (height, letter) in enumerate(zip(heights, letters, strict=True))
                )
                for y, (heights, letters) in enumerate(
                    zip(level.heights, level.ground, strict=True)
                )
            ),
        )
        for level in data.levels
    )
    return replace(data, levels=levels, slopes=tuple(slopes.values()))


def with_floors(data: MapData, extra: int = 2, seed: int = 1) -> MapData:
    """Build more floors on every roof, with the walls of the ground floor, holes and ladders."""
    dice = Dice(seed)
    ground, roof = data.levels
    inside = [at for at, _ in positions(roof, 1)]
    holes = {(at.x, at.y) for at in inside if dice.roll(1, 25) == 1}
    letters = tuple(
        "".join(NOTHING if (x, y) in holes else letter for x, letter in enumerate(row))
        for y, row in enumerate(roof.ground)
    )
    floors = [
        Level(
            ground=letters,
            heights=tuple(
                tuple(
                    height + STOREY * number if letter != NOTHING else 0
                    for height, letter in zip(*row, strict=True)
                )
                for row in zip(roof.heights, letters, strict=True)
            ),
        )
        for number in range(1, extra + 1)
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
    # Each new wall, with the ID of the one below it on the ground floor.
    copies = [
        (wall.id, replace(wall, id=number, edge=edge._replace(level=level)))
        for number, (level, (wall, edge)) in enumerate(product(range(1, extra + 1), walls), first)
    ]
    ladders = [
        Link(a=at._replace(level=level), b=at._replace(level=level + 1), kind="ladder", cost=4)
        for level in range(1, extra + 1)
        for at in inside[level::12]
        if (at.x, at.y) not in holes
    ]

    def taller(building: Structure) -> Structure:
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
        levels=(ground, roof, *floors),
        obstacles=(*data.obstacles, *(copy for _, copy in copies)),
        links=(*data.links, *ladders),
        structures=tuple(map(taller, data.structures)),
    )
