"""Line of sight: what a unit on one tile can see.

Sight is mutual, because a line is always followed from the same one of its two ends. See
docs/rules.md for the rules, and docs/adr/0005-sight-with-real-heights.md for how a whole view is
worked out.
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

# A slice is one number that says what blocks sight at one whole height, or just above it, on
# the whole map. Every tile has a bit in it for its west edge, its north edge and its floor.
_FLOOR = 2
_PLANES = 3


def _bit(x: int, y: int, plane: int, rows: int) -> int:
    """Return the number of a bit in a slice.

    One column is left empty in the west, so that a line can also go north from its start.
    """
    return plane + _PLANES * (y + rows * (x + 1))


def _moved(bits: int, x: int, y: int, rows: int) -> int:
    """Count the bits of a slice from another tile, which may be west of the map."""
    distance = _PLANES * (y + rows * x)
    return bits >> distance if distance >= 0 else bits << -distance


class _Step(NamedTuple):
    """How a line passes through one tile, counted from the tile where it starts.

    It enters and leaves in the middle of a side, in a corner or, at its two ends, in the middle
    of the tile. Those are named by the way to them from the middle.
    """

    x: int
    y: int
    time_in: int
    way_in: tuple[int, int]
    time_out: int
    way_out: tuple[int, int]


@cache
def _route(dx: int, dy: int) -> tuple[int, tuple[_Step, ...]]:
    """List the tiles that a straight line between two tile centers passes through.

    The first number is how long the line takes, which makes every time a whole number.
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
    """List the same tiles for an arc, whose middle is always the end of a step.

    That is where it stops rising. It is above the middle of a tile or of a side, or a corner.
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
    """Return how far above its start a line is at some time, multiplied by `end`.

    With a peak, it goes straight up to that height until half of the time has passed, and then
    straight on to its end.
    """
    if peak is None:
        return rise * time
    if 2 * time <= end:
        return peak * 2 * time
    return peak * end + (rise - peak) * (2 * time - end)


class _Hits(NamedTuple):
    """What a line touches in one tile and on its way out of it, as bits in a slice.

    A line that leaves through a corner has two ways around it, with two edges each. Otherwise
    there is one way, and `other` is 0.
    """

    floor: int
    edges: int
    other: int


@cache
def _hits(dx: int, dy: int, rows: int, *, in_an_arc: bool) -> tuple[_Hits, ...]:
    """List what a line touches, for every step of its route."""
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
    """List the ways out of a tile, each with the edges it crosses. A corner has two."""
    if not (dx and dy):
        return ((edge_beside(tile, dx, dy),),)
    beside, ahead = tile._replace(x=tile.x + dx), tile._replace(y=tile.y + dy)
    return (
        (edge_beside(tile, dx, 0), edge_beside(beside, 0, dy)),
        (edge_beside(tile, 0, dy), edge_beside(ahead, dx, 0)),
    )


class _Line(NamedTuple):
    """What blocks a line, as bits in the slices it passes through.

    Each check and each pair starts with a height, counted from the eyes at the start. A check
    blocks the line if one of its bits is set, and a pair if one is set in each of its two numbers.
    """

    checks: tuple[tuple[int, int], ...]
    pairs: tuple[tuple[int, int, int], ...]


@cache
def _line(dx: int, dy: int, rise: int, rows: int, peak: int | None = None) -> _Line:
    """Prepare a line to eyes that are higher than those at its start by `rise`.

    With a peak, it is an arc that gets that much higher than the eyes at its start.
    """
    end, steps = _route(dx, dy) if peak is None else _arc(dx, dy)
    hits = _hits(dx, dy, rows, in_an_arc=peak is not None)
    checks: dict[int, int] = {}
    pairs: list[tuple[int, int, int]] = []
    enters = 0
    for number, (floor, edges, other) in enumerate(hits):
        leaves = _climb(steps[number].time_out, end, rise, peak)
        low, high = (enters, leaves) if enters < leaves else (leaves, enters)
        for height in range(low // end + 1, -(-high // end)):
            checks[height] = checks.get(height, 0) | floor
        height = leaves // end
        if other:
            pairs.append((height, edges, other))
        elif edges:
            checks[height] = checks.get(height, 0) | edges
        if edges and leaves == height * end:
            goes_on = _climb(steps[number + 1].time_out, end, rise, peak) - leaves
            if goes_on * (leaves - enters) > 0:
                # Here it could slip through exactly where two floors meet.
                pairs.append((height, floor, hits[number + 1].floor))
        enters = leaves
    return _Line(tuple(checks.items()), tuple(pairs))


class _Ray(NamedTuple):
    """The way to a tile nearby, whatever the heights are.

    `touched` has a bit for everything that a line there can hit, and `crossed` only for the
    edges that it cannot get around. They are counted from the tile that is farthest to the west
    in the same view.
    """

    dx: int
    dy: int
    touched: int
    crossed: int


@cache
def _rays(radius: int, rows: int) -> tuple[_Ray, ...]:
    """List the ways to every tile within a distance."""
    steps = range(-radius, radius + 1)
    return tuple(
        _ray(dx, dy, radius, rows)
        for dy in steps
        for dx in steps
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
    """All slices between two heights together.

    `anything` has what is in at least one of them, `walls` what is in every one, and `slopes`
    where a slope might matter.
    """

    anything: int
    walls: int
    slopes: int


class Sight:
    """Answers questions about sight on a grid, and remembers the answers."""

    def __init__(self, grid: Grid) -> None:
        self._grid = grid
        # What a unit can see, if nothing is in the way.
        self._in_view = grid.tiles
        # Units at the two ends of a ladder or stairs always see each other.
        self._linked: dict[Position, set[Position]] = {}
        for link in grid.links:
            self._linked.setdefault(link.a, set()).add(link.b)
            self._linked.setdefault(link.b, set()).add(link.a)
        self._eyes = {at: tile.middle + grid.rules.eye_height for at, tile in grid.tiles.items()}
        self._columns: dict[tuple[int, int], list[tuple[Position, int]]] = {}
        for at in sorted(self._in_view):
            self._columns.setdefault((at.x, at.y), []).append((at, self._eyes[at]))

        # Enough for every row and for the edge below the last one.
        self._rows = 1 << grid.height.bit_length()
        self._slices: dict[int, int] = {}
        # The same slices, counted from the tile where a line starts.
        self._moved_slices: dict[int, dict[tuple[int, int], int]] = {}
        # A slope is not at one height, so it has slices that only say where it might matter.
        self._slopes: dict[tuple[int, int], list[tuple[int, Tile]]] = {}
        self._slope_slices: dict[int, int] = {}
        self._between: dict[tuple[int, int], _Between] = {}

        self._lines: dict[tuple[Position, Position], tuple[tuple[Position, Position], ...]] = {}
        self._visible: dict[tuple[Position, int], frozenset[Position]] = {}
        self._straight: dict[tuple[Position, int], frozenset[Position]] = {}
        # The edges that changed since a straight view was worked out, as bits in a slice.
        self._outdated: dict[tuple[Position, int], int] = {}
        # Only tiles where a unit might lean are in here.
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
            # Ground counts only next to a floor or a slope, where a line could slip through between
            # the two.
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
        """Work out at which heights these edges block sight, on all levels."""
        lowest = min(self._eyes.values(), default=0)
        for x, y, axis in edges:
            for level in range(self._grid.levels):
                edge = Edge(x, y, level, axis)
                surface = self._grid.surface_at(edge)
                if surface is not None:
                    # The ground is solid, but no line goes below the lowest eyes.
                    bottom = surface if level else min(lowest, surface)
                    top = surface + self._grid.edge_height(edge)
                    _fill(self._slices, bottom, top, _bit(x, y, axis, self._rows))
        self._moved_slices = {height: {} for height in self._slices}
        self._between.clear()

    def forget_around(self, edges: tuple[Edge, ...]) -> None:
        """Forget every answer that something on these edges could have changed."""

        def far(tile: Position, distance: int) -> bool:
            return all(max(abs(edge.x - tile.x), abs(edge.y - tile.y)) > distance for edge in edges)

        changed = {(edge.x, edge.y, edge.axis) for edge in edges}
        bits = sum(1 << _bit(*edge, self._rows) for edge in changed)
        self._slices = {height: old & ~bits for height, old in self._slices.items()}
        self._place_edges(changed)
        self._sight_points = {
            tile: points for tile, points in self._sight_points.items() if far(tile, 2)
        }
        self._find_sight_points()
        self._lines.clear()
        for key in self._straight:
            self._outdated[key] = self._outdated.get(key, 0) | bits
        # A unit can lean out by one tile.
        self._visible = {
            key: tiles for key, tiles in self._visible.items() if far(key[0], key[1] + 2)
        }

    def clear_line(self, a: Position, b: Position) -> bool:
        """Say whether nothing is between the eyes of units in the middle of two tiles."""
        start, end = sorted((a, b))
        eyes = self._eyes[start]
        line = _line(end.x - start.x, end.y - start.y, self._eyes[end] - eyes, self._rows)
        return self._open_slices((start.x, start.y), eyes, line) and not (
            self._slopes and self._meets_slope(start, end)
        )

    def clear_arc(self, a: Position, b: Position) -> bool:
        """Say whether something can fly from one unit's eyes to another's in an arc.

        It goes straight up to a point above the middle of the way, and straight down from there.
        """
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
        """Follow a line from slice to slice. Slopes have to be checked separately."""
        # This is asked so often that it avoids calls to other functions where it can.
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
        """Say whether a line goes through a sloping floor, or between a slope and a floor."""
        way = end.x - start.x, end.y - start.y
        length, steps = _route(*way) if peak is None else _arc(*way)
        eyes = self._eyes[start]
        rise = self._eyes[end] - eyes

        def sides(step: _Step, tile: Tile) -> tuple[int, int]:
            """Say if the line enters and leaves above a surface (1), below (-1) or on it (0)."""
            enters = _climb(step.time_in, length, rise, peak)
            leaves = _climb(step.time_out, length, rise, peak)
            return (
                _sign(enters + length * (eyes - tile.toward(*step.way_in))),
                _sign(leaves + length * (eyes - tile.toward(*step.way_out))),
            )

        def slips_through(number: int, side: int) -> bool:
            """Say if a line that comes out on this side goes through exactly where surfaces meet.

            One of them is in the step with this number, and the other in the one before.
            """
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
        """Return the tile, plus the tiles a unit there can lean into, in the order that counts."""
        return self._sight_points.get(tile, (tile,))

    def _find_sight_points(self) -> None:
        """Work out where units can lean, except on tiles where that is known already."""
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
        """Return the ends of the first clear line between units on two tiles, or None."""
        return next(iter(self.sight_lines(a, b)), None)

    def sight_lines(self, a: Position, b: Position) -> tuple[tuple[Position, Position], ...]:
        """Return the ends of every clear line between units on two tiles, in a fixed order.

        One of the ends is a tile beside its unit when that unit has to lean. The line between the
        two tiles comes first. Then the unit on the tile that is first by X, Y and level leans out,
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
        """Return the IDs of what a shot along a clear line shatters, in the order it gets there.

        A grenade shatters the same things, on a line or in an arc. At a corner, both take a way
        around that is open and has no glass wall on it.
        If there is none, every glass wall on the open ways shatters.
        """
        length, steps = _route(end.x - start.x, end.y - start.y)
        eyes = self._eyes[start]
        rise = self._eyes[end] - eyes
        peak = self._peak(start, end) if in_an_arc else None
        found: dict[int, None] = {}
        # The last step ends in the middle of a tile, so it crosses nothing.
        for step in steps[:-1]:
            height = eyes + _climb(step.time_out, length, rise, peak) // length
            here = Position(start.x + step.x, start.y + step.y, 0)
            ways = [
                {pane for edge in way for pane in self._shattering_on(edge, height)}
                for way in _ways_out(here, *step.way_out)
                if not any(self._is_blocked(edge, height) for edge in way)
            ]
            if all(ways):
                found.update(dict.fromkeys(sorted(set[int]().union(*ways))))
        return tuple(found)

    def _is_blocked(self, edge: Edge, height: int) -> bool:
        """Say whether an edge blocks sight at a height, on any level."""
        bit = _bit(edge.x, edge.y, edge.axis, self._rows)
        return bool(self._slices.get(height, 0) >> bit & 1)

    def _shattering_on(self, edge: Edge, height: int) -> Iterable[int]:
        """List the IDs of the glass walls on an edge at a height, on any level."""
        glass_height = self._grid.rules.glass_height
        for level in range(self._grid.levels):
            there = edge._replace(level=level)
            barrier = self._grid.barriers.get(there)
            surface = self._grid.surface_at(there) if barrier else None
            if barrier and surface is not None and surface <= height < surface + glass_height:
                owners = (self._grid.obstacles[owner] for owner in barrier.owners)
                yield from (one.id for one in owners if one.glass and not one.height)

    def can_see(self, a: Position, b: Position) -> bool:
        """Say whether units on two tiles could see each other, however far apart they are."""
        return self.sight_line(a, b) is not None

    def visible_from(self, tile: Position, radius: int) -> frozenset[Position]:
        """Return every tile within a radius that a unit can see, also by leaning out."""
        key = (tile, radius)
        cached = self._visible.get(key)
        if cached is None:
            cached = self._visible[key] = self._find_visible(tile, radius)
        return cached

    def _find_visible(self, tile: Position, radius: int) -> frozenset[Position]:
        """Find where `_find_sight_lines` finds a line, for all tiles together."""
        # Leaning out makes a line up to one tile longer.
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
        """Return every tile near a point that can be seen from there without leaning."""
        key = (point, radius)
        rays = _rays(radius, self._rows)
        seen = self._straight.get(key)
        if seen is None:
            seen = frozenset[Position]()
        else:
            # Only lines past an edge that changed have to be followed again.
            changed = _moved(self._outdated.pop(key, 0), point.x - radius, point.y, self._rows)
            rays = [ray for ray in rays if ray.touched & changed] if changed else ()
        if rays:
            clear, blocked = self._follow(rays, point, radius)
            seen = self._straight[key] = seen.difference(blocked).union(clear)
        return seen

    def _follow(
        self, rays: Iterable[_Ray], point: Position, radius: int
    ) -> tuple[list[Position], list[Position]]:
        """Sort the tiles at the end of some rays into those a point sees and those it does not.

        Most lines have nothing in their way at any height between their two ends, or a wall that
        fills all of it. Only the others have to be followed from slice to slice.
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
        """Put all slices between two heights together, with bits counted from a tile."""
        low, high = key = (min(a, b), max(a, b))
        if key not in self._between:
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
