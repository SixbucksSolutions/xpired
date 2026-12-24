"""The rules in docs/rules.md followed step by step, to judge what both sim engines say about sight.

This takes nothing from the grid but the rules and what the map is made of right now: its tiles, its
obstacles, its ladders and stairs, and which doors are open. It uses fractions, so that nothing has
to be rounded.
"""

from collections import Counter
from collections.abc import Iterator
from fractions import Fraction
from functools import cache
from typing import NamedTuple

from xpired.grid import Grid
from xpired.map_data import (
    DIRECTIONS,
    WEST_EDGE,
    Edge,
    ObstacleData,
    Position,
    Tile,
    distance_squared,
    edge_beside,
)

# A point on a tile: 0, 0 is the middle, 1, 0 the middle of the east side and 1, 1 a corner.
type _Point = tuple[int, int]
type Line = tuple[Position, Position]
MIDDLE = (0, 0)

# Around something in the north, a unit leans west and then east, and so on.
_NORTH, _EAST, _SOUTH, _WEST = DIRECTIONS
_LEANING = {
    "north": (_NORTH, (_WEST, _EAST)),
    "east": (_EAST, (_SOUTH, _NORTH)),
    "south": (_SOUTH, (_EAST, _WEST)),
    "west": (_WEST, (_NORTH, _SOUTH)),
}

# What has to come up, because a rule that never decided anything was not checked.
CASES = (
    "The ground was in the way",
    "Nothing was there on the ground level",
    "A line got past the ground inside a tile",
    "A line went through a floor",
    "A line went exactly between two surfaces",
    "An obstacle was in the way",
    "A line touched the foot of an obstacle",
    "A line touched the top of an obstacle",
    "A line passed below an obstacle",
    "A line ended inside an obstacle",
    "An obstacle was on several tiles",
    "An obstacle was lower than the tile beside it",
    "An obstacle on an upper level was lower than the tile beside it",
    "A wall stood beside a hole",
    "Two level tiles were equally near to a wall beside a hole",
    "A wall stood on a level without a level tile",
    "A door was open",
    "A line got around a corner on only one way",
    "A ladder let two people see each other",
    "A shot broke glass",
    "A shot broke glass above the ground level",
    "A shot went over or under glass",
    "A shot went around glass at a corner",
    "Glass on both ways around a corner broke",
    "Something kept somebody from leaning",
    "A step kept somebody from leaning",
    "Both people leaned out",
    "Somebody was in view only by leaning out",
    *(f"Somebody leaned around something in the {name}" for name in _LEANING),
)


def surface(tile: Tile, point: _Point) -> int:
    """Return how high a tile is at a point.

    A tile rises toward one side only. The sum below is 1 for a point on that side, corners
    included, and -1 on the opposite side. It is 0 in the middle and on the two sides in between,
    where only half of the rise counts.
    """
    up_x, up_y = DIRECTIONS[tile.up]
    match point[0] * up_x + point[1] * up_y:
        case 1:
            return tile.height + tile.rise
        case -1:
            return tile.height
        case _:
            return tile.height + tile.rise // 2


def _sides_of(edge: Edge) -> Iterator[tuple[Position, _Point]]:
    """List the tiles on both sides of an edge, and where the edge is on each."""
    x, y, level, axis = edge
    if axis == WEST_EDGE:
        yield Position(x, y, level), (-1, 0)
        yield Position(x - 1, y, level), (1, 0)
    else:
        yield Position(x, y, level), (0, -1)
        yield Position(x, y - 1, level), (0, 1)


@cache
def _crossings(dx: int, dy: int) -> list[Fraction]:
    """List when a line gets from one tile to the next. It starts at 0 and ends at 1.

    A line goes from the middle of a tile to the middle of another. So it leaves the first tile
    after half a tile, and gets to the next edge after another whole one. Going 2 to the east
    crosses edges at 1/4 and 3/4, and going 1 to the south crosses one at 1/2.
    """
    across_x = {Fraction(2 * i + 1, 2 * abs(dx)) for i in range(abs(dx))}
    across_y = {Fraction(2 * i + 1, 2 * abs(dy)) for i in range(abs(dy))}
    return sorted(across_x | across_y)


def _ways(x: int, y: int, out: _Point) -> list[list[Edge]]:
    """List the ways out of a tile, each with the edges it crosses. A corner has two."""
    here, (dx, dy) = Position(x, y, 0), out
    if dx and dy:
        return [
            [edge_beside(here, dx, 0), edge_beside(Position(x + dx, y, 0), 0, dy)],
            [edge_beside(here, 0, dy), edge_beside(Position(x, y + dy, 0), dx, 0)],
        ]
    return [[edge_beside(here, dx, dy)]]


def _half(aside: Fraction) -> int:
    """Return 1 or -1 for a point half a tile from the middle, which is on a side, and else 0."""
    return int(2 * aside) if abs(2 * aside) == 1 else 0


def _side(height: Fraction, other: int) -> int:
    """Return 1 if a line is above a surface, -1 if it is below, and 0 if it touches it."""
    return (height > other) - (height < other)


class _Solid(NamedTuple):
    """What stands on an edge, and blocks a line from its foot up to its top."""

    foot: int
    top: int
    level: int
    obstacle: ObstacleData


class Witness:
    """A third answer to who sees whom, to judge the other two.

    The sim engines in Python and Rust check each other. That finds nothing when both are wrong in
    the same way, which has happened with sight (docs/rules.md#where-both-sim-engines-are-wrong).
    Sight has the most complicated rules, so they are written down here once more, and this time
    only to be read beside docs/rules.md#sight. This is much too slow for a battle.
    `compare_engines.py` asks it about one or two tiles of each map.

    It counts in fractions, because a line crosses edges at times such as 1/6. A `float` rounds
    that, and then nobody knows whether a line touches the top of a wall exactly or passes just
    below it. The rules treat these two differently. The sim engines have to use whole numbers, and
    are harder to read for that.

    This is for a map as it is now. After a change, make a new one.
    """

    def __init__(self, grid: Grid) -> None:
        self.tiles = grid.tiles
        self.rules = grid.rules
        # How often each rule decided something.
        self.cases: Counter[str] = Counter()
        self._levels = range(max((at.level for at in grid.tiles), default=0) + 1)
        self._linked = [{link.a, link.b} for link in grid.links]
        self._on: dict[Edge, list[ObstacleData]] = {}
        self._taken: set[Position] = set()
        for obstacle in grid.obstacles.values():
            if obstacle.id in grid.open_doors:
                self.cases["A door was open"] += 1
                continue
            self._taken.update(obstacle.tiles)
            self.cases["An obstacle was on several tiles"] += len(obstacle.tiles) > 1
            edges = [
                edge_beside(tile, dx, dy)
                for tile in obstacle.tiles
                for dx, dy in DIRECTIONS
                if tile._replace(x=tile.x + dx, y=tile.y + dy) not in obstacle.tiles
            ]
            for edge in [obstacle.edge] if obstacle.edge else edges:
                self._on.setdefault(edge, []).append(obstacle)
        passable = {letter for letter, kind in grid.terrain.items() if kind.passable}
        self._free = {
            at
            for at, tile in self.tiles.items()
            if tile.terrain in passable and at not in self._taken
        }
        # What was worked out already. The edges are those on the ground level, and `_solids` has
        # what stands there on every level.
        self._ground: dict[Edge, int | None] = {}
        self._solids: dict[Edge, list[_Solid]] = {}
        self._leans: dict[Position, list[Position]] = {}

    def _surface_at(self, edge: Edge) -> int | None:
        """Return the higher of the two surfaces at an edge, or None where there is no tile."""
        sides = [(self.tiles.get(tile), point) for tile, point in _sides_of(edge)]
        return max((surface(tile, point) for tile, point in sides if tile), default=None)

    def _solids_on(self, edge: Edge) -> Iterator[_Solid]:
        higher = self._surface_at(edge)
        for obstacle in self._on.get(edge, ()):
            # It blocks only from the higher surface on, but its top counts from the tile that it
            # stands on. That can be lower, as for a log in a ditch.
            foot = self._beside_a_hole(edge) if higher is None else higher
            if foot is None:
                self.cases["A wall stood on a level without a level tile"] += 1
                continue
            stands_at = foot
            for tile, point in _sides_of(edge):
                if tile in obstacle.tiles:
                    stands_at = surface(self.tiles[tile], point)
            if stands_at < foot:
                self.cases["An obstacle was lower than the tile beside it"] += 1
                self.cases["An obstacle on an upper level was lower than the tile beside it"] += (
                    edge.level > 0
                )
            yield _Solid(foot, stands_at + obstacle.height, edge.level, obstacle)

    def _beside_a_hole(self, edge: Edge) -> int | None:
        """Return how high a wall stands that has no tile on either side."""
        found = sorted(
            (distance_squared(at, Position(*edge[:3])), at)
            for at, tile in self.tiles.items()
            if at.level == edge.level and tile.rise == 0
        )
        if not found:
            return None
        nearest = [self.tiles[at].height for far, at in found if far == found[0][0]]
        self.cases["A wall stood beside a hole"] += 1
        self.cases["Two level tiles were equally near to a wall beside a hole"] += (
            len(set(nearest)) > 1
        )
        return nearest[0]

    def _ground_at(self, edge: Edge) -> int | None:
        """Return how high the ground is at an edge.

        Where there is none, a wall that still stands blocks below its foot too, as if it stood on
        some. The rules list that as a mistake of both sim engines, and this follows them.
        """
        ground = self._surface_at(edge)
        if ground is None:
            ground = next((solid.foot for solid in self._solids_on(edge)), None)
        return ground

    def _solids_above(self, edge: Edge) -> list[_Solid]:
        if edge not in self._solids:
            levels = (edge._replace(level=level) for level in self._levels)
            self._solids[edge] = [solid for each in levels for solid in self._solids_on(each)]
        return self._solids[edge]

    def _blocks(self, edge: Edge, height: Fraction) -> bool:
        if edge not in self._ground:
            self._ground[edge] = self._ground_at(edge)
        ground = self._ground[edge]
        if ground is None:
            self.cases["Nothing was there on the ground level"] += 1
        elif height < ground:
            self.cases["The ground was in the way"] += 1
            return True
        for foot, top, _, _ in self._solids_above(edge):
            if foot <= height < top:
                self.cases["An obstacle was in the way"] += 1
                self.cases["A line touched the foot of an obstacle"] += foot == height
                return True
            self.cases["A line touched the top of an obstacle"] += foot < top == height
            self.cases["A line passed below an obstacle"] += height < foot
        return False

    def _height_at(self, a: Position, b: Position, time: Fraction, *, arc: bool) -> Fraction:
        """Say how high a line is between two units at a time from 0 to 1.

        A straight line rises evenly from one pair of eyes to the other. An arc goes straight up to
        its top, gets there after half of the time, and goes straight down. `left` is how far away
        from the top it is: 1 at both ends, and 0 at the top.
        """
        start, end = (surface(self.tiles[at], MIDDLE) + self.rules.eye_height for at in (a, b))
        if not arc:
            return start + (end - start) * time
        top = max(start, end) - self.rules.eye_height + self.rules.throw_height
        left = abs(1 - 2 * time)
        return top + ((start if time < Fraction(1, 2) else end) - top) * left

    def clear(self, a: Position, b: Position, *, arc: bool = False) -> bool:
        """Follow a line or an arc between the eyes of two units, from tile to tile.

        Nothing blocks it but surfaces, and what stands on edges. A surface is flat or rises evenly,
        and so does the line. So it is enough to look where the line gets from one tile into the
        next. From the tile 0, 0 to 2, 1, these are the turns of the loop:

            Time    Where the line is    It goes on in
            1/4     0.5, 0.25            Tile 1, 0
            1/2     1, 0.5               Tile 1, 1
            3/4     1.5, 0.75            Tile 2, 1
            1       2, 1                 It has arrived

        At each of these times, there are two questions. Has the line gone through a floor since it
        came into this tile? It has if it was above the surface at one end and below it at the
        other. And does anything block it on the edge that it crosses now? At a corner, one of the
        two ways around it has to be open.

        The hard case is a line that touches a surface exactly where two of them meet. It is on
        neither side of them there, so each tile by itself says that it got past. That is why
        `came_from` keeps on which side of the surfaces the line was before.
        """
        dx, dy = b.x - a.x, b.y - a.y
        x, y, point = a.x, a.y, MIDDLE
        entered = self._height_at(a, b, Fraction(0), arc=arc)
        # The line was above (1) or below (-1) these surfaces before it touched the end of them.
        came_from: set[int] = set()
        # An arc also has to be followed to its top and down from there, because it is straight only
        # on both sides of it. Its top can be above the middle of a tile.
        stops = {Fraction(1, 2), Fraction(1)} if arc else {Fraction(1)}
        for time in sorted(stops.union(_crossings(dx, dy))):
            height = self._height_at(a, b, time, arc=arc)
            # Where the line is now, counted from the middle of the tile.
            out = (_half(a.x + dx * time - x), _half(a.y + dy * time - y))
            leaves_to: set[int] = set()
            is_inside = False
            for level in self._levels:
                tile = self.tiles.get(Position(x, y, level))
                if tile is None:
                    continue
                before = _side(entered, surface(tile, point))
                after = _side(height, surface(tile, out))
                # Above one end and below the other. The ground is no floor, and blocks only at
                # edges.
                if level and before * after == -1:
                    self.cases["A line went through a floor"] += 1
                    return False
                is_inside |= before * after == -1
                # It came from above and goes on below, or the other way around, exactly between two
                # surfaces.
                if before == 0 and after and -after in came_from:
                    self.cases["A line went exactly between two surfaces"] += 1
                    return False
                if after == 0 and before:
                    leaves_to.add(before)
            if out != MIDDLE:
                blocked = [
                    any(self._blocks(edge, height) for edge in way) for way in _ways(x, y, out)
                ]
                if all(blocked):
                    return False
                self.cases["A line got around a corner on only one way"] += any(blocked)
                self.cases["A line got past the ground inside a tile"] += is_inside
            came_from = leaves_to
            x, y, entered, point = x + out[0], y + out[1], height, (-out[0], -out[1])
        self.cases["A line ended inside an obstacle"] += b in self._taken
        return True

    def shattered(self, a: Position, b: Position, *, arc: bool = False) -> list[int]:
        """List the glass that a shot along a clear line breaks, in the order it gets there."""
        dx, dy = b.x - a.x, b.y - a.y
        x, y = a.x, a.y
        found: dict[int, None] = {}
        for time in _crossings(dx, dy):
            height = self._height_at(a, b, time, arc=arc)
            out = (_half(a.x + dx * time - x), _half(a.y + dy * time - y))
            broken = [
                {pane for edge in way for pane in self._panes(edge, height)}
                for way in _ways(x, y, out)
                if not any(self._blocks(edge, height) for edge in way)
            ]
            # The shot takes a way that is open and has no glass. If every open way has some, all of
            # it breaks.
            if all(broken):
                self.cases["A shot broke glass"] += 1
                self.cases["Glass on both ways around a corner broke"] += len(broken) > 1
                found.update(dict.fromkeys(sorted(set[int]().union(*broken))))
            elif any(broken):
                self.cases["A shot went around glass at a corner"] += 1
            x, y = x + out[0], y + out[1]
        return list(found)

    def _panes(self, edge: Edge, height: Fraction) -> Iterator[int]:
        """List what breaks on an edge, which reaches from the surface up to `glass_height`."""
        for foot, _, level, obstacle in self._solids_above(edge):
            if obstacle.glass and obstacle.height == 0:
                if foot <= height < foot + self.rules.glass_height:
                    self.cases["A shot broke glass above the ground level"] += level > 0
                    yield obstacle.id
                else:
                    self.cases["A shot went over or under glass"] += 1

    def _height_beside(self, tile: Position, side: _Point) -> int:
        """Return how far what stands on one side of a tile sticks up above the higher surface."""
        solids = self._solids_on(edge_beside(tile, *side))
        return max((top - foot for foot, top, _, _ in solids), default=0)

    def leans(self, tile: Position) -> list[Position]:
        """List the tiles that a unit can lean into, in the order in which it tries them."""
        if tile not in self._leans:
            self._leans[tile] = list(dict.fromkeys(self._find_leans(tile)))
        return self._leans[tile]

    def _find_leans(self, tile: Position) -> Iterator[Position]:
        for name, (side, along) in _LEANING.items():
            if self._height_beside(tile, side) < self.rules.lean_height:
                continue
            for way in along:
                beside = tile._replace(x=tile.x + way[0], y=tile.y + way[1])
                if beside not in self._free:
                    continue
                here, there = self.tiles[tile], self.tiles[beside]
                step = abs(surface(here, way) - surface(there, (-way[0], -way[1])))
                if edge_beside(tile, *way) in self._on:
                    self.cases["Something kept somebody from leaning"] += 1
                elif step > self.rules.easy_step:
                    self.cases["A step kept somebody from leaning"] += 1
                else:
                    self.cases[f"Somebody leaned around something in the {name}"] += 1
                    yield beside

    def lines(self, a: Position, b: Position) -> list[Line]:
        """List the ends of every open line between two units, in the order they are tried.

        Only one of the two leans out. The one on the first tile by position does that first.
        """
        found: list[Line] = []
        if self.clear(a, b):
            found.append((a, b))
        elif {a, b} in self._linked:
            self.cases["A ladder let two people see each other"] += 1
            found.append((a, b))
        from_a = [(point, b) for point in self.leans(a) if self.clear(point, b)]
        to_b = [(a, point) for point in self.leans(b) if self.clear(a, point)]
        self.cases["Both people leaned out"] += bool(from_a and to_b)
        self.cases["Somebody was in view only by leaning out"] += (
            not found and not from_a and to_b != []
        )
        return found + (from_a + to_b if a <= b else to_b + from_a)

    def sees(self, a: Position, b: Position) -> bool:
        return bool(self.lines(a, b))
