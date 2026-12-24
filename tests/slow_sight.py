"""The rules in docs/rules.md followed step by step, as a witness for the fast way in `sight.py`.

This shares nothing with it but the grid. It uses fractions, so that nothing has to be rounded.
"""

from collections.abc import Iterator
from fractions import Fraction

from xpired.grid import Grid
from xpired.map_data import (
    DIRECTIONS,
    WEST_EDGE,
    Edge,
    Position,
    Tile,
    edge_beside,
)

# A point on a tile: 0, 0 is the middle, 1, 0 the middle of the east side and 1, 1 a corner.
type _Point = tuple[int, int]
MIDDLE = (0, 0)


def surface(tile: Tile, point: _Point) -> int:
    up_x, up_y = DIRECTIONS[tile.up]
    match point[0] * up_x + point[1] * up_y:
        case 1:
            return tile.height + tile.rise
        case -1:
            return tile.height
        case _:
            return tile.height + tile.rise // 2


def blocks(grid: Grid, edge: Edge, height: Fraction) -> bool:
    """Say whether the ground or an obstacle blocks a line that crosses an edge."""
    x, y, _, axis = edge
    if axis == WEST_EDGE:
        sides = [(Position(x, y, 0), (-1, 0)), (Position(x - 1, y, 0), (1, 0))]
    else:
        sides = [(Position(x, y, 0), (0, -1)), (Position(x, y - 1, 0), (0, 1))]
    for level in range(grid.levels):
        surfaces = [
            surface(grid.tiles[at._replace(level=level)], point)
            for at, point in sides
            if at._replace(level=level) in grid.tiles
        ]
        if not surfaces:
            surfaces = beside_a_hole(grid, edge._replace(level=level))
        if surfaces:
            bottom = max(surfaces)
            if level == 0 and height < bottom:
                return True
            if bottom <= height < bottom + top_of(grid, edge._replace(level=level), bottom):
                return True
    return False


def beside_a_hole(grid: Grid, edge: Edge) -> list[int]:
    """Return how high a wall stands that has no tile on either side, if there is one."""
    distances = {
        ((at.x - edge.x) ** 2 + (at.y - edge.y) ** 2, at): tile.height
        for at, tile in grid.tiles.items()
        if at.level == edge.level and tile.rise == 0
    }
    return [distances[min(distances)]] if edge in grid.barriers and distances else []


def top_of(grid: Grid, edge: Edge, bottom: int) -> int:
    """Return how far the highest obstacle on an edge sticks up above the higher surface there."""
    tops = [0]
    barrier = grid.barriers.get(edge)
    for obstacle in (grid.obstacles[owner] for owner in barrier.owners) if barrier else ():
        stands_at = bottom
        for tile in obstacle.tiles:
            for dx, dy in DIRECTIONS:
                if edge_beside(tile, dx, dy) == edge:
                    stands_at = surface(grid.tiles[tile], (dx, dy))
        tops.append(stands_at + obstacle.height - bottom)
    return max(tops)


def crossings(dx: int, dy: int) -> list[Fraction]:
    """List when a line gets from one tile to the next. It starts at 0 and ends at 1."""
    across_x = {Fraction(2 * i + 1, 2 * abs(dx)) for i in range(abs(dx))}
    across_y = {Fraction(2 * i + 1, 2 * abs(dy)) for i in range(abs(dy))}
    return sorted(across_x | across_y)


def height_at(grid: Grid, a: Position, b: Position, time: Fraction, *, arc: bool) -> Fraction:
    """Say how high a line is between two units. An arc is highest after half the time."""
    start, end = (grid.tiles[tile].middle + grid.rules.eye_height for tile in (a, b))
    if not arc:
        return start + (end - start) * time
    top = max(grid.tiles[tile].middle for tile in (a, b)) + grid.rules.throw_height
    left = abs(1 - 2 * time)
    return top + ((start if time < Fraction(1, 2) else end) - top) * left


def clear(grid: Grid, a: Position, b: Position, *, arc: bool = False) -> bool:
    """Follow a line or an arc between the eyes of two units, from tile to tile."""
    dx, dy = b.x - a.x, b.y - a.y
    x, y, entered, point = a.x, a.y, height_at(grid, a, b, Fraction(0), arc=arc), MIDDLE
    # The line was above (1) or below (-1) these surfaces before it touched the end of them.
    came_from: set[int] = set()
    # An arc also has to be followed to its top and down from there.
    stops = {Fraction(1, 2), Fraction(1)} if arc else {Fraction(1)}
    for time in sorted(stops.union(crossings(dx, dy))):
        height = height_at(grid, a, b, time, arc=arc)
        # Where the line is now, counted from the middle of the tile. Half a tile is a side.
        aside_x, aside_y = a.x + dx * time - x, a.y + dy * time - y
        out = (int(aside_x * 2) if abs(aside_x) * 2 == 1 else 0, 0)
        out = (out[0], int(aside_y * 2) if abs(aside_y) * 2 == 1 else 0)
        leaves_to: set[int] = set()
        for level in range(grid.levels):
            tile = grid.tiles.get(Position(x, y, level))
            if tile is None:
                continue
            before = _side(entered, surface(tile, point))
            after = _side(height, surface(tile, out))
            if level and before * after == -1:
                return False
            if before == 0 and after and -after in came_from:
                # Two surfaces meet exactly here, and the line goes through between them.
                return False
            if after == 0 and before:
                leaves_to.add(before)
        if out != MIDDLE and all(
            any(blocks(grid, edge, height) for edge in way) for way in ways(x, y, out)
        ):
            return False
        came_from = leaves_to
        x, y, entered, point = x + out[0], y + out[1], height, (-out[0], -out[1])
    return True


def ways(x: int, y: int, out: _Point) -> Iterator[list[Edge]]:
    """List the ways out of a tile, each with the edges it crosses. A corner has two."""
    here, (dx, dy) = Position(x, y, 0), out
    if dx and dy:
        yield [edge_beside(here, dx, 0), edge_beside(Position(x + dx, y, 0), 0, dy)]
        yield [edge_beside(here, 0, dy), edge_beside(Position(x, y + dy, 0), dx, 0)]
    else:
        yield [edge_beside(here, dx, dy)]


def shattered(grid: Grid, a: Position, b: Position, *, arc: bool = False) -> list[set[int]]:
    """List what a shot along a clear line shatters, each time it gets to the next tile."""
    dx, dy = b.x - a.x, b.y - a.y
    x, y = a.x, a.y
    found: list[set[int]] = []
    for time in crossings(dx, dy):
        height = height_at(grid, a, b, time, arc=arc)
        # Half a tile from the middle is a side, and there twice the distance is 1 or -1.
        aside = (2 * (a.x + dx * time - x), 2 * (a.y + dy * time - y))
        out = (
            int(aside[0]) if abs(aside[0]) == 1 else 0,
            int(aside[1]) if abs(aside[1]) == 1 else 0,
        )
        broken = [
            {pane for edge in way for pane in _panes(grid, edge, height)}
            for way in ways(x, y, out)
            if not any(blocks(grid, edge, height) for edge in way)
        ]
        if all(broken):
            found.append(set[int]().union(*broken))
        x, y = x + out[0], y + out[1]
    return [panes for panes in found if panes]


def _panes(grid: Grid, edge: Edge, height: Fraction) -> Iterator[int]:
    """List what shatters on an edge, which reaches from the surface up to `glass_height`."""
    for obstacle in grid.obstacles.values():
        for own in grid.edges_of[obstacle.id]:
            if obstacle.glass and obstacle.height == 0 and own._replace(level=0) == edge:
                bottom = grid.surface_at(own)
                if bottom is not None and bottom <= height < bottom + grid.rules.glass_height:
                    yield obstacle.id


def _side(height: Fraction, other: int) -> int:
    return (height > other) - (height < other)


def height_beside(grid: Grid, tile: Position, side: _Point) -> int:
    """Return how high the obstacles are on one side of a tile, above the higher surface there."""
    beside = Position(tile.x + side[0], tile.y + side[1], tile.level)
    surfaces = [surface(grid.tiles[tile], side)]
    if beside in grid.tiles:
        surfaces.append(surface(grid.tiles[beside], (-side[0], -side[1])))
    return top_of(grid, edge_beside(tile, *side), max(surfaces))


def points(grid: Grid, tile: Position) -> list[Position]:
    """List the tile of a unit and those it can lean into."""
    found = [tile]
    for dx, dy in DIRECTIONS:
        beside = Position(tile.x + dx, tile.y + dy, tile.level)
        if not grid.standable(beside) or edge_beside(tile, dx, dy) in grid.barriers:
            continue
        # It has to be a step along high cover, so that is to the left or right of the step.
        covered = [height_beside(grid, tile, side) for side in ((dy, dx), (-dy, -dx))]
        here, there = grid.tiles[tile], grid.tiles[beside]
        step = abs(surface(here, (dx, dy)) - surface(there, (-dx, -dy)))
        if max(covered) >= grid.rules.lean_height and step <= grid.rules.easy_step:
            found.append(beside)
    return found


def lines(grid: Grid, a: Position, b: Position) -> set[tuple[Position, Position]]:
    """List the ends of every open line between units on two tiles, of whom one may lean out."""
    linked = any({a, b} == {link.a, link.b} for link in grid.links)
    leaning = [(point, b) for point in points(grid, a)] + [(a, point) for point in points(grid, b)]
    return {ends for ends in leaning if (linked and ends == (a, b)) or clear(grid, *ends)}


def sees(grid: Grid, a: Position, b: Position) -> bool:
    return bool(lines(grid, a, b))
