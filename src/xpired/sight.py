"""Line of sight: what a unit on one tile can see.

Sight is mutual, because a line is always followed from the same one of its two ends. See
docs/rules.md#sight for the rules, and docs/adr/0005-sight-with-real-heights.md for how a whole view
is worked out.
"""

from collections.abc import Iterable
from functools import cache
from typing import NamedTuple

from xpired.grid import Grid
from xpired.map_data import (
    DIAGONALS,
    DIRECTIONS,
    NORTH_EDGE,
    WEST_EDGE,
    Edge,
    Position,
    Tile,
    edge_beside,
)

# How this file works
# -------------------
# Take your time with this one. It is one of the hardest parts of the project, and nobody gets it at
# first sight. Four small steps lead to it.
#
# The simple way is to walk along a line from tile to tile, and to ask at each border whether what
# is there is as high as the line. The sim engine in Rust does that. In Python it is too slow,
# because one look around follows hundreds of lines. So this file asks about all borders on the way
# in a single step.
#
# Step 1: many answers in one number
#
# Take a hallway of 8 tiles from west to east. Two walls run across it: one at the west side of tile
# 2 and one at the west side of tile 5. Somebody looks from tile 3 to tile 7. Write down two things
# about the west side of every tile, 1 for yes and 0 for no:
#
#     West side of tile            0 1 2 3 4 5 6 7
#     Is a wall there?             0 0 1 0 0 1 0 0    walls
#     Does the line cross it?      0 0 0 0 1 1 1 1    line
#     Both?                        0 0 0 0 0 1 0 0    walls & line
#
# Each row of ones and zeros can be read as one binary number, and that is how we keep it. This is
# called a bit set or a bit array (https://en.wikipedia.org/wiki/Bit_array). Chess programs do the
# same with their board (https://en.wikipedia.org/wiki/Bitboard).
#
# `&` compares two numbers digit by digit, and gives 1 only where both have a 1. So the last row
# says which walls the line runs into. We do not even have to look which ones they are: if the whole
# number is 0, the line is clear, and if it is anything else, something is in the way. That is one
# `&` in the place of a loop with 8 questions, and it stays one `&` for a whole map.
#
# These are all the operations here (https://en.wikipedia.org/wiki/Bitwise_operation):
#
#     a & b      What is in both
#     a | b      What is in at least one of them
#     a & ~b     What is in `a` and not in `b`
#     1 << 5     The number in which only digit 5 is 1
#     a >> 5     All digits move down by 5 places, so digit 5 becomes digit 0
#
# A digit of a binary number is called a bit, and so the code below says bit. They count from 0.
# Python prints bit 0 on the right, as in any number. The rows here have it on the left, so that
# they run from west to east.
#
# Step 2: one number for each height
#
# Walls are not equally high, and a line can climb. So there is such a number for every whole
# height, and it says what blocks sight at that height. We call it a slice, as if somebody cut the
# map into thin layers. A line that climbs passes through several slices, and has a number to
# compare with each.
#
# Step 3: two shortcuts with `|` and `&`
#
# Say that the wall at 2 is a high one and the wall at 5 a low one. One person stands in a ditch,
# with their eyes at height 2, and the eyes of the other one are at 6. The line between them never
# leaves the heights from 2 to 6, so only these slices matter:
#
#     West side of tile            0 1 2 3 4 5 6 7
#     Slice 2                      0 0 1 0 0 1 0 0
#     Slice 3                      0 0 1 0 0 1 0 0
#     Slice 4                      0 0 1 0 0 0 0 0
#     Slice 5                      0 0 1 0 0 0 0 0
#     Slice 6                      0 0 1 0 0 0 0 0
#     All of them with |           0 0 1 0 0 1 0 0    anything: blocked at one height at least
#     All of them with &           0 0 1 0 0 0 0 0    walls: blocked at every height
#
# With these two, 85 of 100 lines are settled at once (measured at the start of 40 battles), and
# nobody has to know how the line climbs:
#
#     From 2 to 4, it crosses      0 0 0 1 1 0 0 0    Nothing of `anything`, so it is clear
#     From 1 to 4, it crosses      0 0 1 1 1 0 0 0    One of `walls`, so it is blocked
#     From 3 to 7, it crosses      0 0 0 0 1 1 1 1    One of `anything`, but none of `walls`
#
# The last line may pass above the low wall or not. Only such lines are followed slice by slice.
# `_all_between` makes the two numbers, and `_follow` asks the questions.
#
# Step 4: the whole map in one number
#
# The real map has rows too, and more than walls on west sides. So each tile gets three bits: is its
# west edge blocked, is its north edge, and is there a floor? They go from north to south, one
# column after the other. `_bit` says which bit is which. A slice of a usual map has about 2,500 of
# them, and Python's numbers can be as long as we like.
#
# Example: a row of four tiles, a wall on the west edge of the tile x=3, and a unit on x=1 whose
# eyes are at height 6. Can it see x=3? Here is the slice for height 6, with bit 0 on the left. A
# column has room for two rows here, and three bits each.
#
#                                x=-1     x=0      x=1      x=2      x=3
#     The slice                  000 000  000 000  000 000  000 000  100 000
#     Moved, so that x=1 is x=0  000 000  000 000  000 000  100 000  000 000
#     The line to 2 tiles east   000 000  000 000  100 000  100 000  000 000
#
# The line crosses two west edges. `moved & line` is not 0, so the wall is in the way. The third
# number is the same for every line to a tile 2 to the east at the same height, wherever it starts.
# That is why the slice moves and the line does not: `_line` works each one out once, and `@cache`
# keeps it. To move the slice is a single `>>`, which shifts the whole map at once. `_moved` does
# that.
#
# A floor that slopes is at no single height, so `_meets_slope` checks those one by one.
#
# docs/adr/0005-sight-with-real-heights.md has the decision, and what we did not choose.
_FLOOR = 2
_PLANES = 3


def _bit(x: int, y: int, plane: int, rows: int) -> int:
    """Return which bit of a slice stands for one of the three things about a tile.

    `x + 1` leaves a column empty in the west. A line that starts at x=0 and goes north needs it,
    because its `y` is below 0, and no bit may have a number below 0.
    """
    return plane + _PLANES * (y + rows * (x + 1))


def _moved(bits: int, x: int, y: int, rows: int) -> int:
    """Move a slice so that the tile at (x, y) gets the bits that (0, 0) had.

    Tile (x, y) is `rows * x + y` tiles further up in the number, so shifting by that many tiles
    moves all of them at once. The tile may be west of the map, and then the shift goes the other
    way.
    """
    distance = _PLANES * (y + rows * x)
    return bits >> distance if distance >= 0 else bits << -distance


class _Step(NamedTuple):
    """How a line passes through one tile. `x` and `y` count from the tile where the line starts.

    `way_in` and `way_out` are where it enters and leaves, seen from the middle of the tile: (1, 0)
    is the middle of the east side, (1, 1) the corner in the southeast, and (0, 0) the middle
    itself, where a line starts and ends. `_route` says what the times mean.
    """

    x: int
    y: int
    time_in: int
    way_in: tuple[int, int]
    time_out: int
    way_out: tuple[int, int]


@cache
def _route(dx: int, dy: int) -> tuple[int, tuple[_Step, ...]]:
    """List the tiles that a straight line from the middle of one tile to that of another crosses.

    Think of a point that moves along the line, and note the time when it gets to each border. With
    fractions, a line 3 to the east and 1 to the south would cross its first border after 1/6 of the
    way. To stay with whole numbers, the whole way takes `2 * 3 * 1 = 6` units of time, which is the
    first number returned:

    - It crosses to the next column at 1, 3 and 5, which is `x_times`.
    - It crosses to the next row at 3, which is `y_times`.
    - At 3 it does both, so it goes exactly through a corner.
    - So it passes (0, 0), (1, 0), (2, 1) and (3, 1).
    """
    end = 2 * max(abs(dx), 1) * max(abs(dy), 1)
    x_times = {(2 * i - 1) * end // (2 * abs(dx)) for i in range(1, abs(dx) + 1)}
    y_times = {(2 * i - 1) * end // (2 * abs(dy)) for i in range(1, abs(dy) + 1)}
    step_x = 1 if dx > 0 else -1
    step_y = 1 if dy > 0 else -1
    x = y = before = 0
    way_in = (0, 0)
    steps: list[_Step] = []
    for time in sorted(x_times | y_times):
        way_out = (step_x * (time in x_times), step_y * (time in y_times))
        steps.append(_Step(x, y, before, way_in, time, way_out))
        x, y, before = x + way_out[0], y + way_out[1], time
        way_in = (-way_out[0], -way_out[1])
    return end, (*steps, _Step(x, y, before, way_in, end, (0, 0)))


@cache
def _arc(dx: int, dy: int) -> tuple[int, tuple[_Step, ...]]:
    """List the same tiles for a grenade, which rises for half of the way and then falls.

    If the top is inside a tile, that tile becomes two steps. So every step only rises or only
    falls, and its highest and lowest points are at its two ends.
    """
    end, route = _route(dx, dy)
    middle = end // 2
    steps: list[_Step] = []
    for step in route:
        if step.time_in < middle < step.time_out:
            steps.append(step._replace(time_out=middle, way_out=(0, 0)))
            steps.append(step._replace(time_in=middle, way_in=(0, 0)))
        else:
            steps.append(step)
    return end, tuple(steps)


def _climb(time: int, end: int, rise: int, peak: int | None) -> int:
    """Return how far a line is above its start at some time, multiplied by `end`.

    `rise` is how much higher it ends than it starts. At `time` it has done `time / end` of that,
    which is a fraction. Multiplied by `end`, it stays a whole number, and `// end` gives the slice.

    With a `peak` it is an arc: straight up to that height until half of the time is over, and then
    straight on to the end.
    """
    if peak is None:
        return rise * time
    if 2 * time <= end:
        return peak * 2 * time
    return peak * end + (rise - peak) * (2 * time - end)


class _Hits(NamedTuple):
    """What a line can hit in one tile and on the way out of it, as bits of a slice.

    A line that leaves through a side crosses one edge. That is in `edges`, and `other` is 0.

    Through a corner there are two ways around it: east and then south, or south and then east. Each
    crosses two edges. `edges` has those of one way and `other` those of the other, and the line is
    blocked only if something is on both ways.
    """

    floor: int
    edges: int
    other: int


@cache
def _hits(dx: int, dy: int, rows: int, *, in_an_arc: bool) -> tuple[_Hits, ...]:
    steps = _arc(dx, dy)[1] if in_an_arc else _route(dx, dy)[1]
    return tuple(_hits_of(step, rows) for step in steps)


def _hits_of(step: _Step, rows: int) -> _Hits:
    x, y = step.x, step.y
    across_x, across_y = step.way_out
    east, south = x + (across_x > 0), y + (across_y > 0)
    floor = 1 << _bit(x, y, _FLOOR, rows)
    west_edge = 1 << _bit(east, y, WEST_EDGE, rows) if across_x else 0
    north_edge = 1 << _bit(x, south, NORTH_EDGE, rows) if across_y else 0
    if not (across_x and across_y):
        return _Hits(floor, west_edge | north_edge, 0)
    return _Hits(
        floor,
        west_edge | 1 << _bit(x + across_x, south, NORTH_EDGE, rows),
        north_edge | 1 << _bit(east, y + across_y, WEST_EDGE, rows),
    )


def _ways_out(tile: Position, dx: int, dy: int) -> tuple[tuple[Edge, ...], ...]:
    """List the ways out of a tile, each with its edges. A corner has two, see `_Hits`."""
    if not (dx and dy):
        return ((edge_beside(tile, dx, dy),),)
    beside, ahead = tile._replace(x=tile.x + dx), tile._replace(y=tile.y + dy)
    return (
        (edge_beside(tile, dx, 0), edge_beside(beside, 0, dy)),
        (edge_beside(tile, 0, dy), edge_beside(ahead, dx, 0)),
    )


class _Line(NamedTuple):
    """Everything that can block a line, as bits of the slices it passes through.

    - `checks` are (height, bits). The line is blocked if any of these bits is set in that slice.
    - `pairs` are (height, one, other). It is blocked only if a bit of `one` is set and also a bit
      of `other`.

    Heights count from the eyes where the line starts, so that one `_Line` fits all starts.
    """

    checks: tuple[tuple[int, int], ...]
    pairs: tuple[tuple[int, int, int], ...]


@cache
def _line(dx: int, dy: int, rise: int, rows: int, peak: int | None = None) -> _Line:
    """Work out what can block a line that ends `rise` higher than it starts.

    `peak` makes it an arc. It is how much higher than its start the arc gets.
    """
    end, steps = _route(dx, dy) if peak is None else _arc(dx, dy)
    hits = _hits(dx, dy, rows, in_an_arc=peak is not None)
    checks: dict[int, int] = {}
    pairs: list[tuple[int, int, int]] = []
    enters = 0
    for number, (floor, edges, other) in enumerate(hits):
        leaves = _climb(steps[number].time_out, end, rise, peak)
        low, high = (enters, leaves) if enters < leaves else (leaves, enters)
        # Inside a tile, only a floor can be in the way, and a line goes through one when it gets
        # from one side of it to the other. So these are all whole heights between `low` and `high`,
        # without the two themselves. `-(-a // b)` is `a / b` rounded up.
        for height in range(low // end + 1, -(-high // end)):
            checks[height] = checks.get(height, 0) | floor
        height = leaves // end
        if other:
            pairs.append((height, edges, other))
        elif edges:
            checks[height] = checks.get(height, 0) | edges
        # The line leaves this tile at exactly a whole height. If there is a floor at that height in
        # this tile and in the next one, it would slip through exactly where the two meet. The loop
        # above does not notice that, because the line only touches each of them. It has to go on in
        # the same direction, up or down, or it does not get to the other side.
        if edges and leaves == height * end:
            goes_on = _climb(steps[number + 1].time_out, end, rise, peak) - leaves
            if goes_on * (leaves - enters) > 0:
                pairs.append((height, floor, hits[number + 1].floor))
        enters = leaves
    return _Line(tuple(checks.items()), tuple(pairs))


class _Ray(NamedTuple):
    """What a line to a tile nearby can hit, if nobody knows yet how high it starts and ends.

    `touched` has the bits of everything on the way. `crossed` has only the edges that the line
    cannot get around, so none at a corner. The bits count from the west side of the view, which is
    `radius` tiles west of the eyes, because a ray can also go west.
    """

    dx: int
    dy: int
    touched: int
    crossed: int


@cache
def _rays(radius: int, rows: int) -> tuple[_Ray, ...]:
    steps = range(-radius, radius + 1)
    return tuple(
        _ray(dx, dy, radius, rows)
        for dy in steps
        for dx in steps
        # A tile `rows` or more to the north or south would get the bits of another column. There is
        # none on the map anyway.
        if dx * dx + dy * dy <= radius * radius and abs(dy) < rows
    )


def _ray(dx: int, dy: int, radius: int, rows: int) -> _Ray:
    touched = crossed = 0
    for step in _route(dx, dy)[1]:
        floor, edges, other = _hits_of(step._replace(x=step.x + radius), rows)
        touched |= floor | edges | other
        crossed |= 0 if other else edges
    return _Ray(dx, dy, touched, crossed)


class _Between(NamedTuple):
    """All slices from one height to another, put together into one number each.

    - `anything` has the bits that are set in at least one of them.
    - `walls` has those that are set in every one, such as a wall that fills the whole height.
    - `slopes` has the floors where a slope is somewhere between the two heights.
    """

    anything: int
    walls: int
    slopes: int


class Sight:
    def __init__(self, grid: Grid) -> None:
        self._grid = grid
        self._in_view = grid.tiles
        self._linked: dict[Position, set[Position]] = {}
        for link in grid.links:
            self._linked.setdefault(link.a, set()).add(link.b)
            self._linked.setdefault(link.b, set()).add(link.a)
        self._eyes = {at: tile.middle + grid.rules.eye_height for at, tile in grid.tiles.items()}
        # The tiles at each (x, y), one for each level, with the height of somebody's eyes there.
        self._columns: dict[tuple[int, int], list[tuple[Position, int]]] = {}
        for at in sorted(self._in_view):
            self._columns.setdefault((at.x, at.y), []).append((at, self._eyes[at]))

        # How many tiles a column of a slice has room for: the next power of two above the height of
        # the map. One more than the height is needed, because the south side of the last row is the
        # north edge of the row below it. Whatever `@cache` keeps depends on this number, so maps
        # with the same one share it.
        self._rows = 1 << grid.height.bit_length()
        self._slices: dict[int, int] = {}
        # The slices again, by height and then by the tile they were moved to. Many lines start on
        # the same tile, so moving a slice once for all of them saves time.
        self._moved_slices: dict[int, dict[tuple[int, int], int]] = {}
        # A slope is at no single height, so it is not in `_slices`. `_slope_slices` has its floor
        # bit at every height it covers. That says only where it might be in the way, and
        # `_meets_slope` decides.
        self._slopes: dict[tuple[int, int], list[tuple[int, Tile]]] = {}
        self._slope_slices: dict[int, int] = {}
        self._between: dict[tuple[int, int], _Between] = {}

        # Answers from earlier. A view has a tile and a radius as its key: `_visible` has what a
        # unit sees, and `_straight` what it sees without leaning.
        self._lines: dict[tuple[Position, Position], tuple[tuple[Position, Position], ...]] = {}
        self._visible: dict[tuple[Position, int], frozenset[Position]] = {}
        self._straight: dict[tuple[Position, int], frozenset[Position]] = {}
        # For each view in `_straight`: the edges that changed since then, as bits of a slice.
        self._outdated: dict[tuple[Position, int], int] = {}
        # A tile where nobody can lean may be missing here. `_leaning_into` is the same the other
        # way around: who can lean into a tile.
        self._sight_points: dict[Position, tuple[Position, ...]] = {}
        self._leaning_into: dict[Position, list[Position]] = {}

        self._place_floors()
        self._place_edges(
            (x, y, axis)
            for x in range(grid.width + 1)
            for y in range(grid.height + 1)
            for axis in (WEST_EDGE, NORTH_EDGE)
        )
        self._find_sight_points()

    def _place_floors(self) -> None:
        tiles, upper = self._grid.tiles, range(1, self._grid.levels)
        around = ((0, 0), *DIRECTIONS, *DIAGONALS)
        for at, tile in tiles.items():
            x, y, level = at
            # Open ground without a slope or an upper floor on it or around it gets no bit. The
            # ground already blocks lines at the edges of tiles, see `_place_edges`. Its floor bit
            # only matters where a line could slip through between the ground and a floor or a slope
            # beside it.
            if not level and not any(
                (x + dx, y + dy, on) in tiles for dx, dy in around for on in upper
            ):
                near = (tiles.get(Position(x + dx, y + dy, 0)) for dx, dy in around)
                if not any(ground and ground.rise for ground in near):
                    continue
            if tile.rise:
                self._slopes.setdefault((x, y), []).append((level, tile))
            slices = self._slope_slices if tile.rise else self._slices
            _fill(slices, tile.height, tile.height + tile.rise + 1, _bit(x, y, _FLOOR, self._rows))

    def _place_edges(self, edges: Iterable[tuple[int, int, int]]) -> None:
        """Put the edges into the slices: what stands on them, and the ground too.

        An edge fills every slice from its bottom up to its top. The slice of the top is left out,
        because a line that touches the top exactly gets past.
        """
        lowest = min(self._eyes.values(), default=0)
        for x, y, axis in edges:
            for level in range(self._grid.levels):
                edge = Edge(x, y, level, axis)
                surface = self._grid.surface_at(edge)
                if surface is not None:
                    # The ground goes down forever, but no line goes below the lowest eyes on the
                    # map.
                    bottom = surface if level else min(lowest, surface)
                    top = surface + self._grid.edge_height(edge)
                    _fill(self._slices, bottom, top, _bit(x, y, axis, self._rows))
        self._moved_slices = {height: {} for height in self._slices}
        self._between.clear()

    def forget_around(self, edges: tuple[Edge, ...]) -> None:
        """Update the slices after something on these edges changed, and forget what it can affect.

        Following lines is what takes the most time in a battle, see
        docs/speed.md#where-the-time-goes. So this keeps what the change cannot reach:

        - `_visible` keeps the views of units that are too far away.
        - `_straight` keeps all of its views, and `_outdated` notes which edges changed. When
          somebody asks for such a view again, `_straight_from` follows only the lines past those
          edges.
        - `_lines` is simply emptied.
        """

        def far(tile: Position, distance: int) -> bool:
            return all(max(abs(edge.x - tile.x), abs(edge.y - tile.y)) > distance for edge in edges)

        changed = {(edge.x, edge.y, edge.axis) for edge in edges}
        bits = sum(1 << _bit(*edge, self._rows) for edge in changed)
        # Take these edges out of every slice (`& ~bits`), and put them back in as they are now.
        self._slices = {height: old & ~bits for height, old in self._slices.items()}
        self._place_edges(changed)
        # Where somebody can lean depends on the edges around the tile and around the one to lean
        # into. All of those are at most 2 away.
        self._sight_points = {
            tile: points for tile, points in self._sight_points.items() if far(tile, 2)
        }
        self._find_sight_points()
        self._lines.clear()
        for key in self._straight:
            self._outdated[key] = self._outdated.get(key, 0) | bits
        # A unit sees `key[1]` tiles far. Leaning adds one, and the edge on the far side of a tile
        # has the number of the next tile, which adds another.
        self._visible = {
            key: tiles for key, tiles in self._visible.items() if far(key[0], key[1] + 2)
        }

    def clear_line(self, a: Position, b: Position) -> bool:
        """Say whether nothing is between the eyes of units in the middle of two tiles.

        The line always starts at the first of the two by position, whoever asks. So both get the
        same answer, and `x` never goes below 0 on the way, which `_bit` could not number.
        """
        start, end = sorted((a, b))
        eyes = self._eyes[start]
        line = _line(end.x - start.x, end.y - start.y, self._eyes[end] - eyes, self._rows)
        return self._open_slices((start.x, start.y), eyes, line) and not (
            self._slopes and self._meets_slope(start, end)
        )

    def clear_arc(self, a: Position, b: Position) -> bool:
        """Say the same for something that is thrown, which flies up and comes down again."""
        if a not in self._eyes or b not in self._eyes:
            return False
        start, end = sorted((a, b))
        eyes, peak = self._eyes[start], self._peak(start, end)
        line = _line(end.x - start.x, end.y - start.y, self._eyes[end] - eyes, self._rows, peak)
        return self._open_slices((start.x, start.y), eyes, line) and not (
            self._slopes and self._meets_slope(start, end, peak)
        )

    def _peak(self, start: Position, end: Position) -> int:
        """Return how far the top of an arc is above the eyes at its start."""
        rules = self._grid.rules
        higher = max(self._eyes[start], self._eyes[end]) - rules.eye_height
        return higher + rules.throw_height - self._eyes[start]

    def _open_slices(self, start: tuple[int, int], eyes: int, line: _Line) -> bool:
        """Say whether a line is clear, apart from slopes. The top of this file has an example.

        This is asked so often that it avoids calls to other functions, which take long in Python.
        So it looks into `_moved_slices` itself, and calls `_move` only for a slice that was not
        moved to this tile yet. A height without a slice has nothing in the way anywhere on the map.
        """
        slices = self._moved_slices
        for height, bits in line.checks:
            moved = slices.get(eyes + height)
            if moved is not None and (moved.get(start) or self._move(eyes + height, start)) & bits:
                return False
        for height, one, other in line.pairs:
            moved = slices.get(eyes + height)
            if moved is not None:
                found = moved.get(start) or self._move(eyes + height, start)
                if found & one and found & other:
                    return False
        return True

    def _move(self, height: int, start: tuple[int, int]) -> int:
        found = _moved(self._slices[height], *start, self._rows)
        self._moved_slices[height][start] = found
        return found

    def _meets_slope(self, start: Position, end: Position, peak: int | None = None) -> bool:
        """Say whether a line goes through a slope, or exactly where one meets another surface.

        A slope is flat, only tilted, and so is a line within one tile. So it is enough to compare
        the two where the line enters the tile and where it leaves: above (1), below (-1) or exactly
        on the surface (0). From 1 to -1 or back, it went through. The ground is left out of that,
        because ground never blocks inside a tile.

        If the line touches the surface exactly at the border, it could slip through there. It does
        if it comes from one side of a surface in this tile and goes on to the other side of one in
        the next.
        """
        way = end.x - start.x, end.y - start.y
        length, steps = _route(*way) if peak is None else _arc(*way)
        eyes = self._eyes[start]
        rise = self._eyes[end] - eyes

        def sides(step: _Step, tile: Tile) -> tuple[int, int]:
            enters = _climb(step.time_in, length, rise, peak)
            leaves = _climb(step.time_out, length, rise, peak)
            return (
                _sign(enters + length * (eyes - tile.toward(*step.way_in))),
                _sign(leaves + length * (eyes - tile.toward(*step.way_out))),
            )

        def slips_through(number: int, side: int) -> bool:
            """Say whether the line gets to `side` where the step before `number` ends."""
            return (
                0 < number < len(steps)
                and (-side, 0) in surfaces(steps[number - 1])
                and (0, side) in surfaces(steps[number])
            )

        def surfaces(step: _Step) -> Iterable[tuple[int, int]]:
            for level in range(self._grid.levels):
                tile = self._grid.tiles.get(Position(start.x + step.x, start.y + step.y, level))
                if tile:
                    yield sides(step, tile)

        for number, step in enumerate(steps):
            for level, tile in self._slopes.get((start.x + step.x, start.y + step.y), ()):
                enters, leaves = sides(step, tile)
                if (
                    (level and enters * leaves < 0)
                    or (enters and not leaves and slips_through(number + 1, -enters))
                    or (leaves and not enters and slips_through(number, leaves))
                ):
                    return True
        return False

    def sight_points(self, tile: Position) -> tuple[Position, ...]:
        """Return the tile itself, and then those that a unit on it can lean into."""
        return self._sight_points.get(tile, (tile,))

    def _find_sight_points(self) -> None:
        lean_height = self._grid.rules.lean_height
        for (x, y, level, axis), barrier in self._grid.barriers.items():
            if barrier.height >= lean_height:
                beside = Position(x - (axis == WEST_EDGE), y - (axis == NORTH_EDGE), level)
                for tile in (Position(x, y, level), beside):
                    if tile in self._in_view and tile not in self._sight_points:
                        self._sight_points[tile] = (tile, *self._leans(tile))
        self._leaning_into.clear()
        for tile, points in self._sight_points.items():
            for point in points[1:]:
                self._leaning_into.setdefault(point, []).append(tile)

    def _leans(self, tile: Position) -> list[Position]:
        rules = self._grid.rules
        points: list[Position] = []
        for dx, dy in DIRECTIONS:
            if self._grid.edge_height(edge_beside(tile, dx, dy)) < rules.lean_height:
                continue
            # The two directions along the wall. The order counts, because the first of several
            # equally good lines is taken. For a wall in the north it is west and then east, and
            # docs/rules.md#leaning has the rest.
            for side_x, side_y in ((dy, dx), (-dy, -dx)):
                lean = Position(tile.x + side_x, tile.y + side_y, tile.level)
                clear = edge_beside(tile, side_x, side_y) not in self._grid.barriers
                if (
                    clear
                    and self._grid.standable(lean)
                    and abs(self._grid.step_between(tile, lean)) <= rules.easy_step
                    and lean not in points
                ):
                    points.append(lean)
        return points

    def sight_line(self, a: Position, b: Position) -> tuple[Position, Position] | None:
        """Return the first of `sight_lines`, or None if there is none."""
        return next(iter(self.sight_lines(a, b)), None)

    def sight_lines(self, a: Position, b: Position) -> tuple[tuple[Position, Position], ...]:
        """Return the ends of all clear lines between units on two tiles, in the order that counts.

        An end is the tile beside a unit when that unit has to lean. The line between the two tiles
        themselves comes first. Then the unit whose position comes first leans out, whoever asks,
        and then the other one.
        """
        if a not in self._eyes or b not in self._eyes:
            return ()
        key = (a, b) if a <= b else (b, a)
        if key not in self._lines:
            self._lines[key] = tuple(self._find_sight_lines(*key))
        lines = self._lines[key]
        return lines if a <= b else tuple((end, start) for start, end in lines)

    def _find_sight_lines(self, a: Position, b: Position) -> Iterable[tuple[Position, Position]]:
        if b in self._linked.get(a, ()) or self.clear_line(a, b):
            yield a, b
        for point in self.sight_points(a)[1:]:
            if self.clear_line(point, b):
                yield point, b
        for point in self.sight_points(b)[1:]:
            if self.clear_line(a, point):
                yield a, point

    def shattered_by(
        self, start: Position, end: Position, *, in_an_arc: bool = False
    ) -> tuple[int, ...]:
        """Return the IDs of the glass walls that a shot or a grenade breaks, in that order.

        Whoever asks has to know that the way is clear. Glass breaks but does not block sight, so it
        is in no slice, and this has to walk from tile to tile.
        """
        length, steps = _route(end.x - start.x, end.y - start.y)
        eyes = self._eyes[start]
        rise = self._eyes[end] - eyes
        peak = self._peak(start, end) if in_an_arc else None
        found: dict[int, None] = {}
        for step in steps[:-1]:
            height = eyes + _climb(step.time_out, length, rise, peak) // length
            here = Position(start.x + step.x, start.y + step.y, 0)
            ways = [
                {pane for edge in way for pane in self._shattering_on(edge, height)}
                for way in _ways_out(here, *step.way_out)
                if not any(self._is_blocked(edge, height) for edge in way)
            ]
            # `ways` has the glass on each open way out of this tile. A corner has two ways, and one
            # without glass is taken if there is one. Its set is empty, so `all` is false. Otherwise
            # every pane on the open ways breaks. Those reached at the same time go by their IDs.
            if all(ways):
                # A dict keeps the order in which its keys came in, and a set does not.
                found.update(dict.fromkeys(sorted(set[int]().union(*ways))))
        return tuple(found)

    def tiles_below(self, start: Position, end: Position) -> list[Position]:
        """List the tiles that a clear line passes over, without the two at its ends.

        Of several floors above each other, it is the highest one that is not above the line where
        the line leaves the tile. Where there is none, that tile is left out.
        """
        length, steps = _route(end.x - start.x, end.y - start.y)
        eyes = self._eyes[start]
        rise = self._eyes[end] - eyes
        found: list[Position] = []
        for step in steps[1:-1]:
            height = eyes * length + _climb(step.time_out, length, rise, None)
            for at, _ in reversed(self._columns.get((start.x + step.x, start.y + step.y), [])):
                if self._grid.tiles[at].toward(*step.way_out) * length <= height:
                    found.append(at)
                    break
        return found

    def _is_blocked(self, edge: Edge, height: int) -> bool:
        # Move the bit of this edge down to place 0, and cut off all others with `& 1`.
        bit = _bit(edge.x, edge.y, edge.axis, self._rows)
        return bool(self._slices.get(height, 0) >> bit & 1)

    def _shattering_on(self, edge: Edge, height: int) -> Iterable[int]:
        glass_height = self._grid.rules.glass_height
        for level in range(self._grid.levels):
            there = edge._replace(level=level)
            barrier = self._grid.barriers.get(there)
            surface = self._grid.surface_at(there) if barrier else None
            if barrier and surface is not None and surface <= height < surface + glass_height:
                owners = (self._grid.obstacles[owner] for owner in barrier.owners)
                yield from (one.id for one in owners if one.glass and not one.height)

    def can_see(self, a: Position, b: Position) -> bool:
        return self.sight_line(a, b) is not None

    def visible_from(self, tile: Position, radius: int) -> frozenset[Position]:
        """Return every tile that a unit sees within a radius, also by leaning out."""
        key = (tile, radius)
        cached = self._visible.get(key)
        if cached is None:
            cached = self._visible[key] = self._find_visible(tile, radius)
        return cached

    def _find_visible(self, tile: Position, radius: int) -> frozenset[Position]:
        """Work out a view. It has to agree with `sight_lines` for every single tile.

        There are three ways to see a tile: straight, by leaning out, or because somebody there
        could lean out. For the last one, `_leaning_into` turns the question around: whoever could
        lean into a tile that is in plain view is in view too. Leaning moves an end of the line by
        one tile, so the views are worked out one tile farther, and what is too far away is taken
        out at the end.
        """
        straight, *leaning = (
            self._straight_from(point, radius + 1) for point in self.sight_points(tile)
        )
        seen = set(straight).union(*leaning, self._linked.get(tile, ()))
        for point in self._leaning_into.keys() & straight:
            seen.update(self._leaning_into[point])
        x, y, _ = tile
        limit = radius * radius
        return frozenset(at for at in seen if (at.x - x) ** 2 + (at.y - y) ** 2 <= limit)

    def _straight_from(self, point: Position, radius: int) -> frozenset[Position]:
        """Return every tile that can be seen from a point without leaning.

        If the view is known from before, only lines past an edge that changed since are followed
        again.
        """
        key = (point, radius)
        rays = _rays(radius, self._rows)
        seen = self._straight.get(key)
        if seen is None:
            seen = frozenset[Position]()
        else:
            # The bits of a ray count from `radius` tiles west of the point, so these have to as
            # well.
            changed = _moved(self._outdated.pop(key, 0), point.x - radius, point.y, self._rows)
            rays = [ray for ray in rays if ray.touched & changed] if changed else ()
        if rays:
            clear, blocked = self._follow(rays, point, radius)
            seen = self._straight[key] = seen.difference(blocked).union(clear)
        return seen

    def _follow(
        self, rays: Iterable[_Ray], point: Position, radius: int
    ) -> tuple[list[Position], list[Position]]:
        """Return the tiles at the end of these rays that are in view, and those that are not.

        Two quick questions settle most of them. Both use all slices between the two pairs of eyes
        at once, because the line stays between those heights. Step 3 at the top of this file has an
        example with numbers:

        1. Is nothing on the way at any of these heights? Then the line is clear.
        2. Is there an edge on the way that is blocked at all of them? Then it is blocked.

        Only the lines in between, such as one that passes above a low wall on its way down, are
        followed slice by slice.
        """
        x, y, _ = point
        eyes, rows, columns = self._eyes[point], self._rows, self._columns
        between: dict[int, _Between] = {}
        clear: list[Position] = []
        blocked: list[Position] = []
        for dx, dy, touched, crossed in rays:
            there = (x + dx, y + dy)
            for target, other in columns.get(there, ()):
                found = between.get(other)
                if found is None:
                    found = between[other] = self._all_between(eyes, other, x - radius, y)
                if not found.anything & touched:
                    clear.append(target)
                    continue
                if found.walls & crossed:
                    blocked.append(target)
                    continue
                # Always from the first of the two by position, as in `clear_line`.
                if point < target:
                    line = _line(dx, dy, other - eyes, rows)
                    is_open = self._open_slices((x, y), eyes, line)
                else:
                    line = _line(-dx, -dy, eyes - other, rows)
                    is_open = self._open_slices(there, other, line)
                if is_open and found.slopes & touched:
                    is_open = not self._meets_slope(min(point, target), max(point, target))
                (clear if is_open else blocked).append(target)
        return clear, blocked

    def _all_between(self, a: int, b: int, x: int, y: int) -> _Between:
        """Put the slices from height `a` to `b` together, and move them to the tile at (x, y).

        Many tiles are equally high, so the same two heights come up again and again. `_between`
        keeps the result for the whole map.
        """
        low, high = key = (min(a, b), max(a, b))
        if key not in self._between:
            # `|` collects what is in any of the slices, so it starts with nothing. `&` keeps only
            # what is in all of them, so it starts with the first one.
            anything = slopes = 0
            walls = self._slices.get(low, 0)
            for height in range(low, high + 1):
                found = self._slices.get(height, 0)
                anything |= found
                walls &= found
                slopes |= self._slope_slices.get(height, 0)
            self._between[key] = _Between(anything | slopes, walls, slopes)
        return _Between(*(_moved(bits, x, y, self._rows) for bits in self._between[key]))


def _fill(slices: dict[int, int], bottom: int, top: int, bit: int) -> None:
    for height in range(bottom, top):
        slices[height] = slices.get(height, 0) | 1 << bit


def _sign(number: int) -> int:
    return (number > 0) - (number < 0)
