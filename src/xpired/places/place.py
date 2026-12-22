"""How to draw a place.

`xpired/drawing.py` explains how a drawing works and lists what every letter means. A dot is
a tile outside a building that has to stay open, a ~ is water, which nobody can walk on, and
an L is a tile with a ladder to the roof. Everything else inside a drawing with a roof is
indoors. To put something outside next to a building, such as a car or a well, draw a dot in
the corner above it and to its left. These are a wall with a table and a parked car:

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


class Place(NamedTuple):
    name: str
    roof: bool
    rows: tuple[str, ...]
    ground: tuple[str, ...]


def draw(name: str, drawing: str, *, roof: bool) -> Place:
    lines = drawing.strip("\n").split("\n")
    width = max(map(len, lines))
    rows = tuple(line.ljust(width) for line in lines)

    def ground(x: int, y: int) -> str:
        if rows[y][x] == WATER:
            return WATER
        outside = rows[y][x] in (GRASS, LADDER) or rows[y - 1][x - 1] == GRASS
        return INDOORS if roof and not outside else SAME

    floor = ("".join(ground(x, y) for x in range(1, width, 2)) for y in range(1, len(rows), 2))
    return Place(name, roof, rows, tuple(floor))
