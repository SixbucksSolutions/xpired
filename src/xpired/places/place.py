"""How to draw a place.

`xpired/drawing.py` explains how a drawing works and lists what every letter means. A dot is
a tile outside a building that has to stay open, and an L is one with a ladder to the roof.
Everything else inside a drawing with a roof is indoors.
"""

from typing import NamedTuple

# A place has to fit between the two starting areas, whichever way it faces.
LONGEST = 9


class Place(NamedTuple):
    name: str
    roof: bool
    rows: tuple[str, ...]


def draw(name: str, drawing: str, *, roof: bool) -> Place:
    rows = drawing.strip("\n").split("\n")
    width = max(map(len, rows))
    return Place(name, roof, tuple(row.ljust(width) for row in rows))
