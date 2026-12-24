"""Maps and people for rare_fights.py: a village, a wall with a door, a house and open land."""

from collections.abc import Sequence
from dataclasses import replace

from helpers import door, field, ground, unit, wall
from xpired.drawing import GRASS, LEVEL, NOTHING, ROOF, Building, Storey, to_map
from xpired.events import UnitSetup
from xpired.map_data import HIGH, WEST_EDGE, Edge, MapData, Position
from xpired.places.place import Place, draw

# A village of huts

WIDTH = 17
HEIGHT = 14
# A grenade at this tile breaks 8 of the 13 supports of a hut in row 4, and it needs 7 of them.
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

# A high wall with one door in it

DOOR = 99
# The tiles on both sides of the door.
WEST, EAST = ground(4, 5), ground(5, 5)
FAR_EAST = ground(9, 5)


def divided(swings_into: Position = EAST) -> MapData:
    """Return a field with a high wall from top to bottom and one door in it."""
    walls = [wall(y + 1, Edge(5, y, 0, WEST_EDGE), HIGH) for y in range(12) if y != 5]
    way_through = door(DOOR, Edge(5, 5, 0, WEST_EDGE))
    return field(*walls, replace(way_through, swings_into=swings_into))


# A house with stairs

# How much grass there is around the house.
YARD = 5

GROUND_FLOOR = """
+->->-+-+-+
|  U U    |
+         +
|         |
+         +
|        d|
+-+w+ +w+-+
"""
UPSTAIRS = """
+-+-+-+-+-+
|  : :    |
+         +
w        u|
+-+ +-+-+-+
|         w
+-+w+-+w+-+
"""


FLAT_HOUSE = draw("House", GROUND_FLOOR, UPSTAIRS, roof=True)
STAIRS_UP_AND_UP = draw(
    "House",
    GROUND_FLOOR,
    """
+-+-+-+-+-+
|  : :    |
+         +
w         |
+   < <   +
|   U U   w
+-+w+-+w+-+
""",
    """
+-+-+-+-+-+
|         |
+         +
w         |
+         +
|   : :   w
+-+w+-+w+-+
""",
    roof=True,
)


def around(place: Place) -> MapData:
    """Put a place in the middle of an open field."""

    def spread(rows: tuple[str, ...], letter: str, scale: int = 1) -> list[str]:
        edge = letter * (scale * YARD)
        middle = [f"{edge}{row}{edge}" for row in rows]
        blank = [letter * len(middle[0])] * (scale * YARD)
        return [*blank, *middle, *blank]

    upper = [
        Storey(spread(marks, " ", 2), spread(relief, LEVEL), spread(roof, NOTHING))
        for marks, relief, roof in (map(tuple, storey) for storey in place.upper)
    ]
    ground = tuple(row.replace(" ", GRASS) for row in place.ground)
    return to_map(
        "Field",
        spread(ground, GRASS),
        spread(place.rows, " ", 2),
        [Building(place.name, spread(place.roof, NOTHING), upper)],
        spread(place.relief, LEVEL),
    )


def at(x: int, y: int, level: int = 0) -> Position:
    """Count tiles from the northwest corner of the house."""
    return Position(YARD + x, YARD + y, level)


FOOT, LOWER, UPPER, TOP = at(0, 0), at(1, 0), at(2, 0), at(3, 0, 1)


def land_data(relief: Sequence[str], marks: Sequence[str]) -> MapData:
    """Draw open land with its heights."""
    return to_map("Land", [GRASS * len(relief[0])] * len(relief), marks, relief=relief)


# A high wall that runs south from the northern end of a map and stops after row 5.
CORNER = [wall(y + 1, Edge(6, y, 0, WEST_EDGE), HIGH) for y in range(6)]
