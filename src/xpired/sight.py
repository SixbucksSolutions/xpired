"""Line of sight: what a unit on one tile can see.

Sight is mutual: a line from B to A meets the same obstacles as the line from A to B. See
docs/adr/0002-sight-with-bit-masks.md for how a whole view is worked out at once.
"""

from collections.abc import Iterable
from functools import cache
from typing import NamedTuple

from xpired.grid import Grid
from xpired.map_data import (
    DIRECTIONS,
    HIGH,
    LOW,
    NORTH_EDGE,
    STOREY,
    WEST_EDGE,
    Edge,
    Position,
    edge_beside,
)

EYE_HEIGHT = 6
_FLOOR = 2
# The height of a floor, which only matters to lines that go through it.
_THIN = 1

# Each level has a plane of west edges, one of north edges and one of floors.
_PLANES = 3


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
    # Moments along the line, counted in steps small enough to keep every one a whole number.
    end = 2 * STOREY * max(abs(dx), 1) * max(abs(dy), 1) * max(abs(levels), 1)
    x_times = {(2 * i - 1) * end // (2 * abs(dx)) for i in range(1, abs(dx) + 1)}
    y_times = {(2 * i - 1) * end // (2 * abs(dy)) for i in range(1, abs(dy) + 1)}
    floor_at: dict[int, int] = {}
    rise = STOREY * levels
    boundaries = range(1, levels + 1) if levels > 0 else range(0, levels, -1)
    for level in boundaries:
        floor_at[(STOREY * level - EYE_HEIGHT) * end // rise] = level

    step_x = 1 if dx > 0 else -1
    step_y = 1 if dy > 0 else -1
    x = y = 0
    result: list[_Crossing] = []
    for time in sorted(x_times | y_times | floor_at.keys()):
        level, within_level = divmod(EYE_HEIGHT + rise * time // end, STOREY)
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


# Everything that can block sight has a number that says where it is. Taking one number from
# another gives the way between them, as long as no map is this many tiles wide or tall.
_STRIDE = 1000


def _place(x: int, y: int, level: int, plane: int) -> int:
    return x + _STRIDE * (y + _STRIDE * (plane + _PLANES * level))


type _Check = tuple[int, int]


@cache
def _checks(dx: int, dy: int, levels: int) -> tuple[tuple[tuple[_Check, ...], ...], ...]:
    """Turn the crossings of a line into places, counted from the tile the line starts in.

    Each check is a place and the height of the line there. Every crossing needs one of its
    ways to be open.
    """
    return tuple(
        tuple(
            tuple((_place(b.dx, b.dy, b.level, b.axis), b.line_height) for b in way)
            for way in crossing
        )
        for crossing in _crossings(dx, dy, levels)
    )


type _Shadow = tuple[tuple[int, int], ...]


@cache
def _shadows(reach: int, levels: int) -> dict[int, dict[int, _Shadow]]:
    """For each height and each place, list the tiles that something there hides.

    This answers the same question as `_checks` for many tiles at once. Tiles are bits in a
    number, in the order of `_bit`. The first part of a shadow says what it counts for: 0
    hides a tile for good, while 1 and 2 are the two ways past the first corner on a line, 3
    and 4 the ways past the second one, and so on. Those hide a tile in pairs.
    """
    # Something hides whatever is behind it on every line that is lower than its top.
    below: dict[tuple[int, int, int], int] = {}
    for level in range(1 - levels, levels):
        for dx, dy in _circle(reach):
            tile = 1 << _bit(dx, dy, level, reach, levels)
            number = 1
            for ways in _checks(dx, dy, level):
                paired = len(ways) > 1
                for offset, way in enumerate(ways):
                    for place, line_height in way:
                        key = (place, number + offset if paired else 0, line_height)
                        below[key] = below.get(key, 0) | tile
                number += 2 * paired
    shadows: dict[int, dict[int, dict[int, int]]] = {}
    for (place, number, line_height), tiles in below.items():
        for height in (_THIN, LOW, HIGH):
            if height > line_height:
                hidden = shadows.setdefault(height, {}).setdefault(place, {})
                hidden[number] = hidden.get(number, 0) | tiles
    return {
        height: {place: tuple(hidden.items()) for place, hidden in at.items()}
        for height, at in shadows.items()
    }


def _bit(dx: int, dy: int, level: int, reach: int, levels: int) -> int:
    side = 2 * reach + 1
    return dx + reach + side * (dy + reach + side * (level + levels - 1))


@cache
def _places(reach: int, levels: int) -> tuple[int, ...]:
    """List the place of every bit, in the order of `_bit`."""
    steps = range(-reach, reach + 1)
    return tuple(
        _place(dx, dy, level, 0)
        for level in range(1 - levels, levels)
        for dy in steps
        for dx in steps
    )


@cache
def _in_range(radius: int, reach: int, levels: int) -> int:
    """Return a bit for every tile within a distance, on every level."""
    bits = (
        1 << _bit(dx, dy, level, reach, levels)
        for level in range(1 - levels, levels)
        for dx, dy in _circle(radius)
    )
    return sum(bits)


def _numbers_of(bits: int) -> Iterable[int]:
    """List which bits are set."""
    while bits:
        lowest = bits & -bits
        yield lowest.bit_length() - 1
        bits ^= lowest


def _rows_of(tiles: Iterable[tuple[int, int, int]]) -> dict[tuple[int, int], int]:
    """Turn tiles into a number for each row of the map, with a bit for every tile in it."""
    rows: dict[tuple[int, int], int] = {}
    for x, y, level in tiles:
        rows[y, level] = rows.get((y, level), 0) | 1 << x
    return rows


@cache
def _circle(radius: int) -> tuple[tuple[int, int], ...]:
    """List the steps to every tile within a distance."""
    steps = range(-radius, radius + 1)
    return tuple((dx, dy) for dy in steps for dx in steps if dx * dx + dy * dy <= radius * radius)


class Sight:
    """Answers questions about sight on a grid, and remembers the answers."""

    def __init__(self, grid: Grid) -> None:
        self._grid = grid
        # The height of everything that can block sight.
        self._bare = {_place(x, y, level, _FLOOR): _THIN for x, y, level in grid.floors if level}
        self._heights = self._bare
        self._tiles = {_place(*floor, 0): floor for floor in grid.floors}
        self._floor_rows = _rows_of(grid.floors)
        # Only units on these tiles might lean out.
        self._corner_rows: dict[tuple[int, int], int] = {}
        self._hidden: dict[tuple[Position, int], int] = {}
        self._lines: dict[tuple[Position, Position], tuple[Position, Position] | None] = {}
        self._visible: dict[tuple[Position, int], frozenset[Position]] = {}
        self._sight_points: dict[Position, tuple[Position, ...]] = {}
        self._place_barriers()

    def _place_barriers(self) -> None:
        """Work out what blocks sight."""
        heights = {edge: barrier.height for edge, barrier in self._grid.barriers.items()}
        self._heights = self._bare | {
            _place(*edge): height for edge, height in heights.items() if height
        }
        self._corner_rows = _rows_of(
            tile
            for (x, y, level, axis), height in heights.items()
            if height >= HIGH
            for tile in ((x, y, level), (x - (axis == WEST_EDGE), y - (axis == NORTH_EDGE), level))
            if min(tile) >= 0
        )

    def forget_around(self, edges: tuple[Edge, ...]) -> None:
        """Forget every answer that something on these edges could have changed."""

        def far(tile: Position, distance: int) -> bool:
            return all(max(abs(edge.x - tile.x), abs(edge.y - tile.y)) > distance for edge in edges)

        self._place_barriers()
        self._lines.clear()
        self._sight_points = {
            tile: points for tile, points in self._sight_points.items() if far(tile, 2)
        }
        self._hidden = {key: bits for key, bits in self._hidden.items() if far(key[0], key[1] + 1)}
        # A unit can lean out by one tile.
        self._visible = {
            key: tiles for key, tiles in self._visible.items() if far(key[0], key[1] + 2)
        }

    def _clear_line(self, start: Position, end: Position) -> bool:
        x, y, level = start
        heights = self._heights
        here = _place(x, y, level, 0)
        return all(
            any(
                all(heights.get(here + place, 0) <= line_height for place, line_height in way)
                for way in ways
            )
            for ways in _checks(end.x - x, end.y - y, end.level - level)
        )

    def _hidden_from(self, point: Position, reach: int) -> int:
        """Return a bit for every tile around a point that is hidden, in the order of `_bit`."""
        cached = self._hidden.get((point, reach))
        if cached is not None:
            return cached
        here = _place(*point, 0)
        shadows = _shadows(reach, self._grid.levels)
        found: dict[int, int] = {}
        for place, height in self._heights.items():
            for number, tiles in shadows[height].get(place - here, ()):
                found[number] = found.get(number, 0) | tiles
        hidden = found.get(0, 0)
        for number in range(1, max(found, default=0) + 1, 2):
            hidden |= found.get(number, 0) & found.get(number + 1, 0)
        self._hidden[point, reach] = hidden
        return hidden

    def sight_points(self, tile: Position) -> tuple[Position, ...]:
        """Return the tile, plus the tiles a unit there can lean into around high cover."""
        cached = self._sight_points.get(tile)
        if cached is not None:
            return cached
        points = [tile]
        for dx, dy in DIRECTIONS:
            if self._grid.edge_height(edge_beside(tile, dx, dy)) < HIGH:
                continue
            for side_x, side_y in ((dy, dx), (-dy, -dx)):
                lean = Position(tile.x + side_x, tile.y + side_y, tile.level)
                clear = edge_beside(tile, side_x, side_y) not in self._grid.barriers
                if clear and self._grid.standable(lean) and lean not in points:
                    points.append(lean)
        self._sight_points[tile] = result = tuple(points)
        return result

    def sight_line(self, a: Position, b: Position) -> tuple[Position, Position] | None:
        """Return the ends of a clear line between units on two tiles, or None.

        One of the ends is a tile beside its unit when that unit has to lean.
        """
        key = (a, b) if a <= b else (b, a)
        if key not in self._lines:
            self._lines[key] = self._find_sight_line(*key)
        line = self._lines[key]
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
            cached = self._visible[key] = frozenset(self._find_visible(tile, radius))
        return cached

    def _find_visible(self, tile: Position, radius: int) -> Iterable[Position]:
        # Leaning out makes a line up to one tile longer.
        reach, levels = radius + 1, self._grid.levels
        start = _bit(0, 0, 0, reach, levels)
        straight = self._hidden_from(tile, reach)
        hidden = straight
        for point in self.sight_points(tile)[1:]:
            # The same tile has another bit when it is seen from somewhere else.
            moved = _bit(point.x - tile.x, point.y - tile.y, 0, reach, levels) - start
            view = self._hidden_from(point, reach)
            hidden &= view << moved if moved > 0 else view >> -moved
        in_range = _in_range(radius, reach, levels) & self._bits_around(
            self._floor_rows, tile, reach
        )
        seen = in_range & ~hidden
        here, places = _place(*tile, 0), _places(reach, levels)
        corners = self._bits_around(self._corner_rows, tile, reach)
        for number in _numbers_of(in_range & hidden & corners):
            if any(
                not straight >> _bit(x - tile.x, y - tile.y, on - tile.level, reach, levels) & 1
                for x, y, on in self.sight_points(self._tiles[here + places[number]])[1:]
            ):
                seen |= 1 << number
        return (self._tiles[here + places[number]] for number in _numbers_of(seen))

    def _bits_around(self, rows: dict[tuple[int, int], int], tile: Position, reach: int) -> int:
        """Cut the part around a tile out of the rows of the map, in the order of `_bit`."""
        side = 2 * reach + 1
        found = 0
        for (y, level), row in rows.items():
            if abs(y - tile.y) <= reach:
                part = (row << reach >> tile.x) & ((1 << side) - 1)
                found |= part << _bit(
                    -reach, y - tile.y, level - tile.level, reach, self._grid.levels
                )
        return found
