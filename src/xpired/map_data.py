"""What a map is made of, as it is when a battle starts.

This is plain data that goes into a recording. `xpired/grid.py` turns it into a map that can
be walked on and shot at. Everything uses whole numbers, so another language can reproduce the
same answers exactly.

Positions are (x, y, level). X grows to the east and y grows to the south. A level says which
surface it is, counted from the ground up, and not how high it is.

Obstacles, links and structures know which tiles they belong to. A tile knows nothing about
them, so an obstacle or a link can disappear without a change to the tiles.
"""

from collections.abc import Iterator
from dataclasses import dataclass
from typing import NamedTuple

# Heights share one scale, whether they belong to the ground, an obstacle or a pair of eyes.
LOW = 4
HIGH = 8
# From one floor of a building to the next.
STOREY = 8

# What the cover of an obstacle takes off the chance to hit somebody behind it.
POOR_COVER = 10
LOW_COVER = 20
HIGH_COVER = 40

WEST_EDGE = 0
NORTH_EDGE = 1

# What it takes to break an obstacle.
ANYTHING = 0
EXPLOSIONS = 1
UNBREAKABLE = 2


class Position(NamedTuple):
    x: int
    y: int
    level: int


class Edge(NamedTuple):
    """The west (axis 0) or north (axis 1) side of a tile, so that every edge has one name."""

    x: int
    y: int
    level: int
    axis: int


# North, east, south and west. A slope names its direction by its place in this list.
DIRECTIONS = ((0, -1), (1, 0), (0, 1), (-1, 0))
DIAGONALS = ((1, -1), (1, 1), (-1, 1), (-1, -1))


def edge_beside(tile: Position, dx: int, dy: int) -> Edge:
    """Return the edge on one side of a tile. Exactly one of dx and dy is nonzero."""
    if dx:
        return Edge(tile.x + (dx > 0), tile.y, tile.level, WEST_EDGE)
    return Edge(tile.x, tile.y + (dy > 0), tile.level, NORTH_EDGE)


def distance_squared(a: Position, b: Position) -> int:
    return (a.x - b.x) ** 2 + (a.y - b.y) ** 2


@dataclass(frozen=True, slots=True, kw_only=True)
class TerrainType:
    """What a tile is made of. The rules read the answers and never the name or the letter.

    - `letter` stands for this terrain in every tile made of it.
    - `passable` says whether anybody can stand on it.
    - `cost` is added to the cost of a step. The harder of the two tiles counts.
    """

    letter: str
    name: str
    passable: bool
    cost: int


class Tile(NamedTuple):
    """One place to stand on or look at, and everything about it.

    - `terrain` is the letter of what it is made of.
    - `height` is that of its low side. A ditch is below 0.
    - `rise` says how much higher its other side is, toward the direction `up`, as in
      `DIRECTIONS`. It is an even number, and 0 for a level tile, whose `up` means nothing.
    """

    x: int
    y: int
    level: int
    terrain: str
    height: int
    up: int = 0
    rise: int = 0

    @property
    def position(self) -> Position:
        return Position(self.x, self.y, self.level)

    @property
    def middle(self) -> int:
        """How high somebody on this tile stands."""
        return self.height + self.rise // 2

    def toward(self, dx: int, dy: int) -> int:
        """Return how high the surface is at a side or a corner, named by the way to it."""
        up_x, up_y = DIRECTIONS[self.up]
        return self.middle + self.rise // 2 * (dx * up_x + dy * up_y)


@dataclass(frozen=True, slots=True, kw_only=True)
class ObstacleData:
    """Something in the way. It stands on tiles, or on the edge between two of them.

    - `height` is how far up it blocks sight. Something people can see through has 0.
    - `crossable` says whether people can climb over it, or walk through it if it is a door.
    - `cover` is what it takes off the chance to hit somebody behind it.
    - `toughness` says what can damage it: anything, only explosions or nothing. What nothing
      can damage may have 0 `hp`.
    - `glass` says whether it has glass in it. With a `height` of 0, it is glass all the way up,
      and every shot or grenade that goes through it breaks it, whatever its `hp` is.
    - `starts_open` says whether a door is open when a battle starts, and is None for everything
      that is not a door. An open door blocks nothing, so the other answers are about a closed one.
    - `swings_into` is the tile on one side of a door that it moves through when it opens or
      closes, and is None for everything that is not a door.
    - `tiles` are where it stands, and nobody can stand on them. An obstacle on an edge has
      no tiles. A door is always on an edge.
    """

    id: int
    kind: str
    height: int
    crossable: bool
    cover: int
    hp: int
    toughness: int
    glass: bool
    starts_open: bool | None
    swings_into: Position | None
    tiles: tuple[Position, ...]
    edge: Edge | None


def edges_of(obstacle: ObstacleData) -> Iterator[Edge]:
    """List the edges an obstacle is on: its own, or the outer sides of its tiles."""
    if obstacle.edge is not None:
        yield obstacle.edge
    for tile in obstacle.tiles:
        for dx, dy in DIRECTIONS:
            if Position(tile.x + dx, tile.y + dy, tile.level) not in obstacle.tiles:
                yield edge_beside(tile, dx, dy)


@dataclass(frozen=True, slots=True, kw_only=True)
class Link:
    """A ladder or stairway between two tiles, usable in both directions.

    `cost` takes the place of what a step to the next tile costs.
    """

    a: Position
    b: Position
    kind: str
    cost: int


@dataclass(frozen=True, slots=True, kw_only=True)
class Structure:
    """A list of what belongs to one building. Movement, sight and cover never read it.

    - `tiles` are its floors and its roof.
    - `obstacles` are the IDs of its walls and of everything inside it.
    - `links` are the numbers of its ladders and stairs, counted from 0 in the map's list.
    - `supports` are the IDs of the obstacles that carry it. It stands as long as at least
      `needs` of them are left, and it never collapses when that is 0.
    """

    name: str
    tiles: tuple[Position, ...]
    obstacles: tuple[int, ...]
    links: tuple[int, ...]
    supports: tuple[int, ...]
    needs: int


@dataclass(frozen=True, slots=True, kw_only=True)
class MapData:
    """A whole map. `tiles` has no entry for a place where there is nothing, such as open air."""

    name: str
    width: int
    height: int
    terrain: tuple[TerrainType, ...]
    tiles: tuple[Tile, ...]
    obstacles: tuple[ObstacleData, ...]
    links: tuple[Link, ...]
    structures: tuple[Structure, ...]
