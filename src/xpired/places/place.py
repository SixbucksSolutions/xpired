"""How to draw a place.

`xpired/drawing.py` explains how a drawing works and lists what every letter means. A dot is
a tile outside a building that has to stay open. A ~ is water, which nobody can walk on, and
boats beside it float. An L is a tile with a ladder to the roof. Everything else inside a
drawing with a roof is indoors. To put something outside next to a building, such as a car or
a well, draw a dot in the corner above it and to its left. A dot between two tiles with the same
letter makes them one thing. These are a wall with a table and a parked car:

    -+.+
    d|v
    -+ +
"""

from typing import NamedTuple

from xpired.drawing import GRASS, INDOORS, LADDER, WATER

# A place has to fit between the two starting areas, whichever way it faces.
LONGEST = 9
# Ground that a place does not change.
SAME = " "
BOAT = "N"


class Place(NamedTuple):
    name: str
    roof: bool
    rows: tuple[str, ...]
    ground: tuple[str, ...]


def _by_water(rows: tuple[str, ...], x: int, y: int) -> bool:
    beside = ((x - 2, y), (x + 2, y), (x, y - 2), (x, y + 2))
    return any(
        0 < column < len(rows[0]) and 0 < row < len(rows) and rows[row][column] == WATER
        for column, row in beside
    )


def draw(name: str, drawing: str, *, roof: bool, yard: str = SAME) -> Place:
    """Read a drawing. `yard` is what the ground outside is made of, such as asphalt."""
    lines = drawing.strip("\n").split("\n")
    width = max(map(len, lines))
    rows = tuple(line.ljust(width) for line in lines)

    def ground(x: int, y: int) -> str:
        if rows[y][x] == WATER or (rows[y][x] == BOAT and _by_water(rows, x, y)):
            return WATER
        outside = rows[y][x] in (GRASS, LADDER) or rows[y - 1][x - 1] == GRASS
        return INDOORS if roof and not outside else yard

    floor = ("".join(ground(x, y) for x in range(1, width, 2)) for y in range(1, len(rows), 2))
    return Place(name, roof, rows, tuple(floor))
