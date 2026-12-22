"""Maps as text drawings, which are easy to write by hand, turn around and print.

A drawing of W by H tiles has 2W + 1 columns and 2H + 1 rows. Tiles are at odd columns
and odd rows, and the edges between them are at the places in between, so this is a room
of two tiles with a window on its left, a hay bale and a doorway on its right:

    +-+-+
    wh
    +-+-+
"""

from collections.abc import Iterable, Iterator, Sequence
from typing import NamedTuple

from xpired.grid import (
    DIRECTIONS,
    HIGH,
    LOW,
    NORTH_EDGE,
    WEST_EDGE,
    Edge,
    Link,
    MapData,
    ObstacleData,
    Position,
    edge_beside,
)

GRASS = "."
INDOORS = "_"
TRACK = "="
CROPS = ","
WATER = "~"
FORD = ":"
CREEK = ";"
STREET = "+"
PAVEMENT = "#"
COBBLES = "o"
DECK = "|"
DIRT = "-"
SAND = "'"
SNOW = "*"

LADDER = "L"
SOLDIER = "S"
ALIEN = "A"

# How many ways a drawing can face: four turns, each with a mirrored version.
WAYS = 8
# From this way on, a drawing lies on its side.
SIDEWAYS = 4


class Kind(NamedTuple):
    name: str
    height: int
    hp: int


WALLS = {
    "-": Kind("wall", HIGH, 6),
    "|": Kind("wall", HIGH, 6),
    "w": Kind("window", LOW, 3),
    "s": Kind("stone wall", LOW, 6),
    "e": Kind("hedge", LOW, 4),
    "f": Kind("fence", LOW, 2),
    "i": Kind("railing", LOW, 4),
    "m": Kind("bank", LOW, 20),
    "y": Kind("wooden wall", HIGH, 3),
    "/": Kind("paper wall", HIGH, 1),
    "{": Kind("canvas", HIGH, 1),
    "#": Kind("mud wall", HIGH, 8),
    ":": Kind("trellis", LOW, 1),
}
BLOCKS = {
    "a": Kind("altar", LOW, 8),
    "b": Kind("bush", LOW, 2),
    "B": Kind("barrel", LOW, 3),
    "c": Kind("crate", HIGH, 4),
    "C": Kind("container", HIGH, 16),
    "d": Kind("table", LOW, 3),
    "D": Kind("flower bed", LOW, 2),
    "E": Kind("wood pile", LOW, 5),
    "F": Kind("fountain", LOW, 12),
    "g": Kind("gravestone", LOW, 4),
    "G": Kind("generator", LOW, 8),
    "h": Kind("hay bale", LOW, 3),
    "H": Kind("beehive", LOW, 2),
    "I": Kind("pillar", HIGH, 12),
    "j": Kind("bench", LOW, 3),
    "J": Kind("palm tree", HIGH, 6),
    "k": Kind("boulder", LOW, 12),
    "K": Kind("bicycle rack", LOW, 3),
    "l": Kind("log", LOW, 4),
    "M": Kind("statue", HIGH, 12),
    "n": Kind("counter", LOW, 5),
    "N": Kind("boat", LOW, 5),
    "o": Kind("water tank", LOW, 8),
    "O": Kind("silo", HIGH, 14),
    "p": Kind("pew", LOW, 3),
    "P": Kind("pallets", LOW, 4),
    "q": Kind("machine", HIGH, 10),
    "Q": Kind("sofa", LOW, 3),
    "r": Kind("rubble", LOW, 8),
    "R": Kind("cart", LOW, 4),
    "t": Kind("tree", HIGH, 6),
    "T": Kind("tractor", HIGH, 12),
    "u": Kind("bed", LOW, 3),
    "v": Kind("car", LOW, 6),
    "V": Kind("van", HIGH, 8),
    "W": Kind("well", LOW, 12),
    "x": Kind("shelves", HIGH, 4),
    "X": Kind("wreck", HIGH, 10),
    "Y": Kind("climbing frame", LOW, 4),
    "z": Kind("dumpster", LOW, 8),
    "Z": Kind("planter", LOW, 6),
    "!": Kind("standing stone", HIGH, 14),
    "$": Kind("fuel pump", LOW, 5),
    "%": Kind("pipes", LOW, 8),
    "&": Kind("campfire", LOW, 2),
    ">": Kind("conveyor", LOW, 5),
    "?": Kind("stove", LOW, 6),
    "@": Kind("boiler", HIGH, 10),
    "^": Kind("snowdrift", LOW, 5),
    "0": Kind("jar", LOW, 3),
    "1": Kind("stone lantern", LOW, 6),
    "2": Kind("snowmobile", LOW, 5),
    "3": Kind("market stall", LOW, 3),
    "4": Kind("radio mast", HIGH, 5),
    "5": Kind("termite mound", HIGH, 10),
    "6": Kind("cactus", HIGH, 3),
    "7": Kind("bamboo", HIGH, 3),
    "8": Kind("shrine", HIGH, 8),
    "9": Kind("scooter", LOW, 2),
    "=": Kind("bus", HIGH, 12),
    "[": Kind("scaffolding", LOW, 4),
}
PARAPET = Kind("parapet", LOW, 6)


def turn(rows: Sequence[str], way: int) -> list[str]:
    """Turn or mirror a drawing. Way 0 leaves it as it is."""
    turned = ["".join(column) for column in zip(*rows, strict=True)] if way & 4 else list(rows)
    if way & 1:
        turned = [row[::-1] for row in turned]
    return turned[::-1] if way & 2 else turned


def places(marks: Sequence[str], mark: str) -> list[Position]:
    """Return every tile with a mark on it, in reading order."""
    return [
        Position(column, row, 0)
        for row, line in enumerate(marks[1::2])
        for column, found in enumerate(line[1::2])
        if found == mark
    ]


def to_map(name: str, ground: Sequence[str], marks: Sequence[str]) -> MapData:
    """Turn a drawing of the ground and one of everything on it into a map."""
    height, width = len(ground), len(ground[0])
    land = [Position(x, y, 0) for y in range(height) for x in range(width) if ground[y][x] != WATER]
    roof = {Position(x, y, 1) for x, y, _ in land if ground[y][x] == INDOORS}
    found = [*_obstacles(marks), *_parapets(roof)]
    return MapData(
        name=name,
        width=width,
        height=height,
        levels=2,
        ground=tuple(ground),
        floors=(*land, *sorted(roof, key=lambda tile: (tile.y, tile.x))),
        obstacles=tuple(
            ObstacleData(
                id=number, kind=kind.name, height=kind.height, hp=kind.hp, edges=edges, tile=tile
            )
            for number, (kind, edges, tile) in enumerate(found, start=1)
        ),
        links=tuple(
            Link(a=foot, b=next(_roof_beside(foot, roof))) for foot in places(marks, LADDER)
        ),
    )


type _Found = tuple[Kind, tuple[Edge, ...], Position | None]


def _obstacles(marks: Sequence[str]) -> Iterable[_Found]:
    for row, line in enumerate(marks):
        for column, mark in enumerate(line):
            x, y = column // 2, row // 2
            on_column, on_row = column % 2 == 1, row % 2 == 1
            if on_column and on_row:
                if mark in BLOCKS:
                    tile = Position(x, y, 0)
                    edges = tuple(edge_beside(tile, dx, dy) for dx, dy in DIRECTIONS)
                    yield BLOCKS[mark], edges, tile
            elif on_column != on_row and mark in WALLS:
                yield WALLS[mark], (Edge(x, y, 0, NORTH_EDGE if on_column else WEST_EDGE),), None


def _parapets(roof: set[Position]) -> Iterable[_Found]:
    for tile in sorted(roof):
        for dx, dy in DIRECTIONS:
            if Position(tile.x + dx, tile.y + dy, 1) not in roof:
                yield PARAPET, (edge_beside(tile, dx, dy),), None


def _roof_beside(foot: Position, roof: set[Position]) -> Iterator[Position]:
    beside = (Position(foot.x + dx, foot.y + dy, 1) for dx, dy in DIRECTIONS)
    return (tile for tile in beside if tile in roof)
