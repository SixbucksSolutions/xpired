"""Maps and people for rare_fights.py: a village, a wall with a door, a house and open land."""

from collections.abc import Sequence
from dataclasses import replace

from helpers import door, field, ground, unit, wall
from xpired.drawing import GRASS, LEVEL, NOTHING, ROOF, Building, Storey, to_map
from xpired.events import UnitSetup
from xpired.map_data import HIGH, WEST_EDGE, Edge, MapData, Position
from xpired.places.place import Place, draw

WIDTH = 17
HEIGHT = 14
# A grenade at this tile breaks 8 of the 13 supports of a hut in row 4. The hut needs 7 of them, so
# it will collapse.
TARGET = ground(7, 4)


def village(*tops: int, door: str = " ") -> MapData:
    """Draw a hut for each row given: 5 tiles by 2, with its doorway in the southeast.

    Each has two windows in the west, a table inside, and a ladder to its flat roof outside in the
    north. `xpired/drawing.py` explains the letters.

    In a drawing, the tile x, y is in column 2x + 1 of row 2y + 1, and its edges are around it.
    `put` counts from the corner in the northwest of a tile: 1 down and 1 across is the tile itself,
    1 down and 0 across is its west edge, and 0 down and 1 across is its north edge.
    """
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


DOOR = 99
# The tiles on both sides of the door in `divided`.
WEST, EAST = ground(4, 5), ground(5, 5)
FAR_EAST = ground(9, 5)


def divided(swings_into: Position = EAST) -> MapData:
    """Divide a field by a high wall from north to south, with one door in it."""
    walls = [wall(y + 1, Edge(5, y, 0, WEST_EDGE), HIGH) for y in range(12) if y != 5]
    way_through = door(DOOR, Edge(5, 5, 0, WEST_EDGE))
    return field(*walls, replace(way_through, swings_into=swings_into))


# How many tiles of grass `around` puts on each side of a house.
YARD = 5

# The floors of a house, in the letters that `xpired/places/place.py` explains. `U U` are two
# stairs, and `: :` is the hole above them.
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
|    U U  w
+-+w+-+w+-+
""",
    """
+-+-+-+-+-+
|         |
+         +
w         |
+         +
|    : :  w
+-+w+-+w+-+
""",
    roof=True,
)


def around(place: Place) -> MapData:
    """Put a house in the middle of a field.

    `scale` is 2 for the drawings with walls, because these have two letters for each tile, one for
    the tile and one for its edge. All others have one.
    """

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


# The way upstairs: the tile in front of the stairs, both stairs, and the tile where they end.
FOOT, LOWER, UPPER, TOP = at(0, 0), at(1, 0), at(2, 0), at(3, 0, 1)


def land_data(relief: Sequence[str], marks: Sequence[str]) -> MapData:
    return to_map("Land", [GRASS * len(relief[0])] * len(relief), marks, relief=relief)


# A high wall that runs south from the northern end of a map and stops after row 5.
CORNER = [wall(y + 1, Edge(6, y, 0, WEST_EDGE), HIGH) for y in range(6)]
