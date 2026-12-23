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

A building with several floors has a drawing for each, from the ground floor up. They all have the
same size, so that a wall is in the same place on every page. Everything on an upper floor is under
the roof too, apart from tiles with a dot, a ladder or a dot in their corner, as on the ground.
Where the floor below still has a building there, such a tile is its roof, and a door can lead out
to it.

A U is a stair, and the arrow in its corner points up. Two in a row climb a storey, so the tile
behind them is on the same floor and the tile ahead of them on the next one, where they lead. A `:`
is a hole in an upper floor. There has to be one above each stair, and people see and shoot through
it. It can also be the upper half of a tall room. These are two floors of a house. Its stairs are in
the first row and go up to the right, from a room with a table to one with a bed:

    +->->-+-+    +-+-+-+-+
    |  U U  |    |  : :  |
    +       +    +       +
    |  d    |    |i     u|
    +-+(+-+-+    +-+w+-+-+

People can get on the lower stair from its side as well. The sides of stairs have to be open or
against an outer wall, because a wall there stands on the stairs and so sticks out through the
floor above.

The roof is flat and has a low wall around it. Nobody can stand on a `steep` one, such as the roof
of a tent, so nothing should lead up to it. An L leads to the roof beside it, however high that is,
and stairs on the top floor come out on the roof.

What the ground is made of does not matter to the roof. Indoor ground is a plain floor unless
`floor` says something else, such as `floor=DIRT` for a stable.
"""

from collections.abc import Callable
from functools import partial
from itertools import zip_longest
from typing import NamedTuple

from xpired.drawing import (
    ARROWS,
    GRASS,
    HEIGHTS,
    HOLE,
    INDOORS,
    LADDER,
    LEVEL,
    NOTHING,
    ROOF,
    STAIRS,
    STEEP_ROOF,
    WATER,
    Storey,
)

# A place has to fit between the two starting areas, whichever way it faces.
LONGEST = 9
# Ground that a place does not change.
SAME = " "
BOAT = "N"
# A tile of an upper floor that is not there.
GAP = ":"
STAIR = "U"


class Place(NamedTuple):
    """A drawing, and a letter for every tile of its ground, its roof and its relief.

    `roof` says what is above each tile, with `NOTHING` where that is the open sky. A place
    without a roof has nothing anywhere. `upper` has the floors above the ground floor.
    """

    name: str
    roof: tuple[str, ...]
    rows: tuple[str, ...]
    ground: tuple[str, ...]
    relief: tuple[str, ...]
    upper: tuple[Storey, ...] = ()


def _by_water(rows: tuple[str, ...], x: int, y: int) -> bool:
    beside = ((x - 2, y), (x + 2, y), (x, y - 2), (x, y + 2))
    return any(
        0 < column < len(rows[0]) and 0 < row < len(rows) and rows[row][column] == WATER
        for column, row in beside
    )


def _covered(rows: tuple[str, ...], x: int, y: int) -> bool:
    """Say whether a tile in the drawing of a building is under its roof."""
    outside = rows[y][x] in (GRASS, LADDER) or rows[y - 1][x - 1] == GRASS
    return not outside and not _wet(rows, x, y)


def _wet(rows: tuple[str, ...], x: int, y: int) -> bool:
    return rows[y][x] == WATER or (rows[y][x] == BOAT and _by_water(rows, x, y))


def draw(
    name: str,
    *drawings: str,
    roof: bool,
    steep: bool = False,
    yard: str = SAME,
    floor: str = INDOORS,
) -> Place:
    """Read a drawing for every floor, from the ground up.

    `yard` is what the ground outside is made of, such as asphalt, and `floor` is what it is
    made of under the roof. Nobody can stand on a `steep` roof.
    """
    lines = [drawing.strip("\n").split("\n") for drawing in drawings]
    width = max(len(line) for page in lines for line in page)
    pages = [tuple(line.ljust(width) for line in page) for page in lines]
    if len({len(page) for page in pages}) > 1:
        raise ValueError(f"The floors of {name} do not have the same size.")
    rows = pages[0]

    def ground(x: int, y: int) -> str:
        if _wet(rows, x, y):
            return WATER
        if not (roof and _covered(rows, x, y)):
            return yard
        return STAIRS if rows[y][x] == STAIR else floor

    def height(page: tuple[str, ...], x: int, y: int) -> str:
        corner = page[y - 1][x - 1]
        return corner if corner in HEIGHTS or corner in ARROWS else LEVEL

    def each_tile(letter: Callable[[int, int], str]) -> tuple[str, ...]:
        columns = range(1, width, 2)
        return tuple("".join(letter(x, y) for x in columns) for y in range(1, len(rows), 2))

    top = STEEP_ROOF if steep else ROOF
    reliefs = [each_tile(partial(height, page)) for page in pages]
    roofs = [
        each_tile(partial(_above, page, upper, top)) if roof else each_tile(lambda _x, _y: NOTHING)
        for page, upper in zip_longest(pages, pages[1:])
    ]
    upper = tuple(map(Storey, pages[1:], reliefs[1:], roofs[1:], strict=True))
    return Place(name, roofs[0], rows, each_tile(ground), reliefs[0], upper)


def _above(page: tuple[str, ...], upper: tuple[str, ...] | None, top: str, x: int, y: int) -> str:
    """Return what is above a tile, given the drawing of the next floor if there is one."""
    if not _covered(page, x, y):
        return NOTHING
    if upper is None or not _covered(upper, x, y):
        return HOLE if page[y][x] == STAIR else top
    if page[y][x] == STAIR and upper[y][x] != GAP:
        raise ValueError(f"There is no hole in the floor above the stairs at {x // 2}, {y // 2}.")
    return {GAP: HOLE, STAIR: STAIRS}.get(upper[y][x], INDOORS)
