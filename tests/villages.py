"""Long huts on open ground, for tests in which a building falls."""

from helpers import ground, unit
from xpired.drawing import GRASS, NOTHING, ROOF, Building, to_map
from xpired.events import UnitSetup
from xpired.map_data import MapData, Position

WIDTH = 17
HEIGHT = 14
# A grenade on this tile breaks 8 of the 13 supports of the first hut, which needs 7 of them.
TARGET = ground(7, 4)


def village(*tops: int, door: str = " ") -> MapData:
    """Draw a hut for each row given: 5 tiles by 2, with its doorway in the southeast."""
    marks = [[" "] * (2 * WIDTH + 1) for _ in range(2 * HEIGHT + 1)]

    def put(x: int, y: int, down: int, across: int, mark: str) -> None:
        marks[2 * y + down][2 * x + across] = mark

    for top in tops:
        for x in range(6, 11):
            put(x, top, 0, 1, "-")
            put(x, top + 2, 0, 1, "-" if x < 10 else door)
        for y in (top, top + 1):
            put(6, y, 1, 0, "w")
            put(11, y, 1, 0, "|")
        put(9, top, 1, 1, "d")
        put(6, top - 1, 1, 1, "L")
    buildings = [
        Building(
            f"Hut {number}",
            [
                "".join(
                    ROOF if 6 <= x < 11 and y in (top, top + 1) else NOTHING for x in range(WIDTH)
                )
                for y in range(HEIGHT)
            ],
        )
        for number, top in enumerate(tops)
    ]
    return to_map("Village", [GRASS * WIDTH] * HEIGHT, ["".join(row) for row in marks], buildings)


def roof(x: int, y: int) -> Position:
    return Position(x, y, 1)


def soldier(at: Position, unit_id: int = 1, hp: int = 5) -> UnitSetup:
    return unit(unit_id, "soldiers", at, hp=hp)


def alien(
    at: Position, unit_id: int = 9, *, hp: int = 5, sight: int = 10, speed: int = 12
) -> UnitSetup:
    return unit(unit_id, "aliens", at, hp=hp, sight=sight, speed=speed)


THROWER = soldier(ground(2, 4))
