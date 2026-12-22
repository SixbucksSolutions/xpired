"""The battlefield: tiles, obstacles, movement and line of sight.

Everything here uses whole numbers, so another language can reproduce the same
answers exactly. Positions are (x, y, level). X grows to the east, y grows to
the south and level 0 is the ground.

Obstacles sit on the edges between tiles. A crate is four edges around a tile
nobody can stand on, so walls and crates share one set of rules.
"""

from __future__ import annotations

import heapq
from collections.abc import Iterable
from dataclasses import dataclass
from fractions import Fraction
from functools import cache
from typing import NamedTuple

LEVEL_HEIGHT = 8
EYE_HEIGHT = 6
LOW = 4
HIGH = 8

STEP_COST = 2
DIAGONAL_COST = 3
VAULT_COST = 3
CLIMB_COST = 4

WEST_EDGE = 0
NORTH_EDGE = 1
_FLOOR = 2

# Each level has a plane of west edges, one of north edges and one of floors.
_PLANES = 3


class Position(NamedTuple):
    x: int
    y: int
    level: int


class Edge(NamedTuple):
    """The west (axis 0) or north (axis 1) side of a tile."""

    x: int
    y: int
    level: int
    axis: int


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
class ObstacleData:
    id: int
    kind: str
    height: int
    hp: int
    edges: tuple[Edge, ...]
    tile: Position | None


@dataclass(frozen=True, slots=True, kw_only=True)
class Link:
    """A ladder or stairway between two tiles, usable in both directions."""

    a: Position
    b: Position


@dataclass(frozen=True, slots=True, kw_only=True)
class MapData:
    """A map as it is when a battle starts.

    `ground` has a row of text for each row of tiles, with a letter for what the ground is:
    `.` grass, `,` crops, `=` track, `:` ford, `;` creek, `~` water, `+` street,
    `#` pavement and `_` indoors. Only water matters to the rules, because it has no floor to
    stand on.
    """

    name: str
    width: int
    height: int
    levels: int
    ground: tuple[str, ...]
    floors: tuple[Position, ...]
    obstacles: tuple[ObstacleData, ...]
    links: tuple[Link, ...]


class _Blocker(NamedTuple):
    """Something on a sight line, as offsets from the tile the line starts in.

    An edge blocks when it is taller than `line_height`. A floor blocks when it exists.
    """

    dx: int
    dy: int
    level: int
    axis: int
    line_height: int


type _Crossing = tuple[tuple[_Blocker, ...], ...]


@cache
def _crossings(dx: int, dy: int, levels: int) -> tuple[_Crossing, ...]:
    """List what a straight line between two tile centers passes through.

    Each crossing holds one or two ways past it, and the line is clear if either
    way is open. Two ways exist when the line runs exactly through a corner.
    That keeps sight mutual: the line from B to A meets the same obstacles.
    """
    x_times = {Fraction(2 * i - 1, 2 * abs(dx)) for i in range(1, abs(dx) + 1)}
    y_times = {Fraction(2 * i - 1, 2 * abs(dy)) for i in range(1, abs(dy) + 1)}
    floor_at: dict[Fraction, int] = {}
    rise = LEVEL_HEIGHT * levels
    boundaries = range(1, levels + 1) if levels > 0 else range(0, levels, -1)
    for level in boundaries:
        floor_at[Fraction(LEVEL_HEIGHT * level - EYE_HEIGHT, rise)] = level

    step_x = 1 if dx > 0 else -1
    step_y = 1 if dy > 0 else -1
    x = y = 0
    result: list[_Crossing] = []
    for time in sorted(x_times | y_times | floor_at.keys()):
        line_height = EYE_HEIGHT + rise * time
        level = line_height // LEVEL_HEIGHT
        within_level = int(line_height - level * LEVEL_HEIGHT)
        old = (x, y)
        across_x = time in x_times
        across_y = time in y_times

        def x_edge(row: int, x: int = x, level: int = level, h: int = within_level) -> _Blocker:
            return _Blocker(max(x, x + step_x), row, level, WEST_EDGE, h)

        def y_edge(column: int, y: int = y, level: int = level, h: int = within_level) -> _Blocker:
            return _Blocker(column, max(y, y + step_y), level, NORTH_EDGE, h)

        if across_x and across_y:
            result.append(((x_edge(y), y_edge(x + step_x)), (y_edge(x), x_edge(y + step_y))))
        elif across_x:
            result.append(((x_edge(y),),))
        elif across_y:
            result.append(((y_edge(x),),))
        x += step_x if across_x else 0
        y += step_y if across_y else 0
        if time in floor_at:
            tiles = sorted({old, (x, y)})
            result.append(tuple((_Blocker(*tile, floor_at[time], _FLOOR, 0),) for tile in tiles))
    return tuple(result)


type _Check = tuple[int, int]


@cache
def _checks(
    dx: int, dy: int, levels: int, columns: int, rows: int
) -> tuple[tuple[_Check, ...], tuple[tuple[tuple[_Check, ...], ...], ...]]:
    """Turn the crossings of a line into places in a map's list of heights.

    Each check is a place, counted from the tile the line starts in, and the height of
    the line there. Every check in the first part must pass. In the second part, each
    crossing needs only one of its ways to be open.
    """
    always: list[_Check] = []
    either: list[tuple[tuple[_Check, ...], ...]] = []
    for crossing in _crossings(dx, dy, levels):
        ways = tuple(
            tuple(
                (b.dx + columns * (b.dy + rows * (b.axis + _PLANES * b.level)), b.line_height)
                for b in way
            )
            for way in crossing
        )
        if len(ways) == 1:
            always.extend(ways[0])
        else:
            either.append(ways)
    return tuple(always), tuple(either)


@cache
def _circle(radius: int) -> tuple[tuple[int, int], ...]:
    """List the steps to every tile within a distance."""
    steps = range(-radius, radius + 1)
    return tuple((dx, dy) for dy in steps for dx in steps if dx * dx + dy * dy <= radius * radius)


class BattleMap:
    """The current state of a map. Obstacles can be damaged and destroyed."""

    def __init__(self, data: MapData) -> None:
        self.width = data.width
        self.height = data.height
        self.levels = data.levels
        self.floors = frozenset(data.floors)
        self.obstacles = {obstacle.id: obstacle for obstacle in data.obstacles}
        self.obstacle_hp = {obstacle.id: obstacle.hp for obstacle in data.obstacles}
        self._links: dict[Position, list[Position]] = {}
        for link in data.links:
            self._links.setdefault(link.a, []).append(link.b)
            self._links.setdefault(link.b, []).append(link.a)
        self.blocked: set[Position] = set()
        self._edges: dict[tuple[int, int, int, int], int] = {}
        self._edge_owners: dict[Edge, list[int]] = {}
        # The height of everything that can block sight, in one flat list. Floors count as 1.
        self._columns = data.width + 1
        self._rows = data.height + 1
        self._bare = [0] * (self._columns * self._rows * _PLANES * data.levels)
        for x, y, level in data.floors:
            self._bare[self._place(x, y, level, _FLOOR)] = 1
        self._heights = self._bare
        self._sight: dict[tuple[Position, Position], tuple[Position, Position] | None] = {}
        self._visible: dict[tuple[Position, int], frozenset[Position]] = {}
        self._sight_points: dict[Position, tuple[Position, ...]] = {}
        self._neighbors: dict[Position, tuple[tuple[Position, int], ...]] = {}
        self._place_obstacles()

    def _place_obstacles(self) -> None:
        """Work out which edges and tiles are blocked, and forget most remembered answers."""
        self.blocked.clear()
        self._edges.clear()
        self._edge_owners.clear()
        self._sight.clear()
        self._sight_points.clear()
        self._neighbors.clear()
        self._heights = self._bare.copy()
        for obstacle in self.obstacles.values():
            if obstacle.tile:
                self.blocked.add(obstacle.tile)
            for edge in obstacle.edges:
                self._edges[edge] = max(self._edges.get(edge, 0), obstacle.height)
                self._edge_owners.setdefault(edge, []).append(obstacle.id)
                self._heights[self._place(*edge)] = self._edges[edge]

    def _place(self, x: int, y: int, level: int, plane: int) -> int:
        return x + self._columns * (y + self._rows * (plane + _PLANES * level))

    def damage(self, obstacle_id: int, amount: int) -> int:
        """Damage an obstacle, remove it at zero and return what it has left."""
        left = max(0, self.obstacle_hp[obstacle_id] - amount)
        self.obstacle_hp[obstacle_id] = left
        if left == 0:
            removed = self.obstacles.pop(obstacle_id)
            self._place_obstacles()
            # What a unit sees can only change when the obstacle was within its view.
            self._visible = {
                (tile, radius): tiles
                for (tile, radius), tiles in self._visible.items()
                if all(
                    max(abs(edge.x - tile.x), abs(edge.y - tile.y)) > radius + 2
                    for edge in removed.edges
                )
            }
        return left

    # Movement

    def standable(self, tile: Position) -> bool:
        return tile in self.floors and tile not in self.blocked

    def edge_height(self, edge: Edge) -> int:
        return self._edges.get(edge, 0)

    def neighbors(self, tile: Position) -> tuple[tuple[Position, int], ...]:
        """List the tiles one step away, each with its movement cost."""
        cached = self._neighbors.get(tile)
        if cached is None:
            cached = self._neighbors[tile] = tuple(self._find_neighbors(tile))
        return cached

    def _find_neighbors(self, tile: Position) -> Iterable[tuple[Position, int]]:
        for dx, dy in DIRECTIONS:
            target = Position(tile.x + dx, tile.y + dy, tile.level)
            if self.standable(target):
                height = self.edge_height(edge_beside(tile, dx, dy))
                if height < HIGH:
                    yield target, VAULT_COST if height else STEP_COST
        for dx, dy in DIAGONALS:
            target = Position(tile.x + dx, tile.y + dy, tile.level)
            if self.standable(target) and self._open_corner(tile, dx, dy):
                yield target, DIAGONAL_COST
        for target in self._links.get(tile, ()):
            if self.standable(target):
                yield target, CLIMB_COST

    def _open_corner(self, tile: Position, dx: int, dy: int) -> bool:
        beside = Position(tile.x + dx, tile.y, tile.level)
        ahead = Position(tile.x, tile.y + dy, tile.level)
        return (
            self.standable(beside)
            and self.standable(ahead)
            and not self.edge_height(edge_beside(tile, dx, 0))
            and not self.edge_height(edge_beside(tile, 0, dy))
            and not self.edge_height(edge_beside(beside, 0, dy))
            and not self.edge_height(edge_beside(ahead, dx, 0))
        )

    def step_cost(self, start: Position, end: Position) -> int | None:
        return next((cost for tile, cost in self.neighbors(start) if tile == end), None)

    def reach(
        self,
        start: Position,
        budget: int | None = None,
        avoid: frozenset[Position] = frozenset(),
    ) -> dict[Position, tuple[int, Position | None]]:
        """Map each reachable tile to its cost and the tile before it on a cheapest path."""
        found: dict[Position, tuple[int, Position | None]] = {start: (0, None)}
        queue = [(0, start)]
        while queue:
            cost, tile = heapq.heappop(queue)
            if cost > found[tile][0]:
                continue
            for target, step in self.neighbors(tile):
                total = cost + step
                if target in avoid or (budget is not None and total > budget):
                    continue
                if target not in found or total < found[target][0]:
                    found[target] = (total, tile)
                    heapq.heappush(queue, (total, target))
        return found

    # Sight and cover

    def _clear_line(self, start: Position, end: Position) -> bool:
        x, y, level = start
        heights = self._heights
        here = self._place(x, y, level, 0)
        always, either = _checks(end.x - x, end.y - y, end.level - level, self._columns, self._rows)
        for place, line_height in always:
            if heights[here + place] > line_height:
                return False
        for ways in either:
            for way in ways:
                for place, line_height in way:
                    if heights[here + place] > line_height:
                        break
                else:
                    break
            else:
                return False
        return True

    def sight_points(self, tile: Position) -> tuple[Position, ...]:
        """Return the tile, plus the tiles a unit there can lean into around high cover."""
        cached = self._sight_points.get(tile)
        if cached is not None:
            return cached
        points = [tile]
        for dx, dy in DIRECTIONS:
            if self.edge_height(edge_beside(tile, dx, dy)) < HIGH:
                continue
            for side_x, side_y in ((dy, dx), (-dy, -dx)):
                lean = Position(tile.x + side_x, tile.y + side_y, tile.level)
                clear = not self.edge_height(edge_beside(tile, side_x, side_y))
                if clear and self.standable(lean) and lean not in points:
                    points.append(lean)
        self._sight_points[tile] = result = tuple(points)
        return result

    def sight_line(self, a: Position, b: Position) -> tuple[Position, Position] | None:
        """Return the ends of a clear line between units on two tiles, or None.

        One of the ends is a tile beside its unit when that unit has to lean.
        """
        key = (a, b) if a <= b else (b, a)
        if key not in self._sight:
            self._sight[key] = self._find_sight_line(*key)
        line = self._sight[key]
        return line if line is None or a <= b else (line[1], line[0])

    def _find_sight_line(self, a: Position, b: Position) -> tuple[Position, Position] | None:
        for point in self.sight_points(a):
            if self._clear_line(point, b):
                return point, b
        for point in self.sight_points(b):
            if self._clear_line(a, point):
                return a, point
        return None

    def can_see(self, a: Position, b: Position) -> bool:
        """Say whether units on two tiles could see each other in good light."""
        return self.sight_line(a, b) is not None

    def visible_from(self, tile: Position, radius: int) -> frozenset[Position]:
        """Return every floor tile a unit can see, limited by how far it sees at night."""
        key = (tile, radius)
        cached = self._visible.get(key)
        if cached is None:
            # Remembering each of these lines would take longer than working it out.
            cached = self._visible[key] = frozenset(
                target
                for level in range(self.levels)
                for dx, dy in _circle(radius)
                if (target := Position(tile.x + dx, tile.y + dy, level)) in self.floors
                and (
                    self._find_sight_line(tile, target)
                    if tile <= target
                    else self._find_sight_line(target, tile)
                )
            )
        return cached

    def cover_around(self, tile: Position) -> tuple[int, ...]:
        """Return the height of the cover to the north, east, south and west of a tile."""
        return tuple(self.edge_height(edge_beside(tile, dx, dy)) for dx, dy in DIRECTIONS)

    def cover(self, tile: Position, attacker: Position) -> tuple[int, int | None]:
        """Return the height and ID of the best cover between a tile and an attacker."""
        best: tuple[int, int | None] = (0, None)
        for dx, dy in DIRECTIONS:
            if dx * (attacker.x - tile.x) + dy * (attacker.y - tile.y) <= 0:
                continue
            edge = edge_beside(tile, dx, dy)
            height = self.edge_height(edge)
            if height > best[0]:
                owner = min(
                    owner
                    for owner in self._edge_owners[edge]
                    if self.obstacles[owner].height == height
                )
                best = (height, owner)
        return best
