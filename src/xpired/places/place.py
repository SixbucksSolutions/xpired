"""How to draw a place.

`xpired/drawing.py` explains how a drawing works and lists what every letter means. A dot is
a tile outside a building that has to stay open. A ~ is water, which nobody can walk on, and
boats beside it float. An L is a tile with a ladder to the roof. In a drawing with a roof,
everything else is under that roof. To put something outside next to a building, such as a car or
a well, draw a dot in the corner above it and to its left. A dot between two tiles with the same
letter makes them one thing. These are a wall with a table and a parked car:

    -+.+
    d|v
    -+ +

The corner above and to the left of a tile can also say how high the ground is there, in the
letters of a relief (see `xpired/drawing.py`): a digit for higher ground, a `-` for a ditch and an
arrow that points up a slope. The land around a place is level. This is a ditch with a log in it.
A slope at its left end leads up and out of it, to the left:

    < - - +
         l
    + + + +

What the ground is made of does not matter to the roof. Indoor ground is a plain floor unless
`floor` says something else, such as `floor=DIRT` for a stable.
"""

from collections.abc import Callable
from typing import NamedTuple

from xpired.drawing import ARROWS, GRASS, HEIGHTS, INDOORS, LADDER, LEVEL, ROOF, WATER
from xpired.map_data import NOTHING

# A place has to fit between the two starting areas, whichever way it faces.
LONGEST = 9
# Ground that a place does not change.
SAME = " "
BOAT = "N"


class Place(NamedTuple):
    """A drawing, and a letter for every tile of its ground, its roof and its relief.

    `roof` says what is above each tile, with `NOTHING` where that is the open sky. A place
    without a roof has nothing anywhere.
    """

    name: str
    roof: tuple[str, ...]
    rows: tuple[str, ...]
    ground: tuple[str, ...]
    relief: tuple[str, ...]


def _by_water(rows: tuple[str, ...], x: int, y: int) -> bool:
    beside = ((x - 2, y), (x + 2, y), (x, y - 2), (x, y + 2))
    return any(
        0 < column < len(rows[0]) and 0 < row < len(rows) and rows[row][column] == WATER
        for column, row in beside
    )


def draw(name: str, drawing: str, *, roof: bool, yard: str = SAME, floor: str = INDOORS) -> Place:
    """Read a drawing.

    `yard` is what the ground outside is made of, such as asphalt, and `floor` is what it is
    made of under the roof.
    """
    lines = drawing.strip("\n").split("\n")
    width = max(map(len, lines))
    rows = tuple(line.ljust(width) for line in lines)

    def wet(x: int, y: int) -> bool:
        return rows[y][x] == WATER or (rows[y][x] == BOAT and _by_water(rows, x, y))

    def covered(x: int, y: int) -> bool:
        outside = rows[y][x] in (GRASS, LADDER) or rows[y - 1][x - 1] == GRASS
        return roof and not outside and not wet(x, y)

    def ground(x: int, y: int) -> str:
        if wet(x, y):
            return WATER
        return floor if covered(x, y) else yard

    def above(x: int, y: int) -> str:
        return ROOF if covered(x, y) else NOTHING

    def height(x: int, y: int) -> str:
        corner = rows[y - 1][x - 1]
        return corner if corner in HEIGHTS or corner in ARROWS else LEVEL

    def each_tile(letter: Callable[[int, int], str]) -> tuple[str, ...]:
        columns = range(1, width, 2)
        return tuple("".join(letter(x, y) for x in columns) for y in range(1, len(rows), 2))

    return Place(name, each_tile(above), rows, each_tile(ground), each_tile(height))
