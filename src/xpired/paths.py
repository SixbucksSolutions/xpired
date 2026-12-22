"""Movement: where a unit can go from a tile, and what it costs."""

import heapq
from collections.abc import Iterable

from xpired.grid import Grid
from xpired.map_data import DIAGONALS, DIRECTIONS, Position, edge_beside

STEP_COST = 2
DIAGONAL_COST = 3
VAULT_COST = 3


class Paths:
    """Answers questions about movement on a grid, and remembers the answers."""

    def __init__(self, grid: Grid) -> None:
        self._grid = grid
        self._links: dict[Position, list[tuple[Position, int]]] = {}
        for link in grid.links:
            self._links.setdefault(link.a, []).append((link.b, link.cost))
            self._links.setdefault(link.b, []).append((link.a, link.cost))
        self._neighbors: dict[Position, tuple[tuple[Position, int], ...]] = {}

    def forget(self) -> None:
        """Forget every answer, because an obstacle is gone or a door moved."""
        self._neighbors.clear()

    def neighbors(self, tile: Position) -> tuple[tuple[Position, int], ...]:
        """List the tiles one step away, each with its movement cost."""
        cached = self._neighbors.get(tile)
        if cached is None:
            cached = self._neighbors[tile] = tuple(self._find_neighbors(tile))
        return cached

    def _find_neighbors(self, tile: Position) -> Iterable[tuple[Position, int]]:
        grid = self._grid
        for dx, dy in DIRECTIONS:
            target = Position(tile.x + dx, tile.y + dy, tile.level)
            if grid.standable(target):
                barrier = grid.barriers.get(edge_beside(tile, dx, dy))
                if barrier is None or barrier.crossable:
                    step = VAULT_COST if barrier else STEP_COST
                    yield target, step + self._extra(tile, target)
        for dx, dy in DIAGONALS:
            target = Position(tile.x + dx, tile.y + dy, tile.level)
            if grid.standable(target) and self._open_corner(tile, dx, dy):
                yield target, DIAGONAL_COST + self._extra(tile, target)
        for target, cost in self._links.get(tile, ()):
            if grid.standable(target):
                yield target, cost + self._extra(tile, target)

    def _extra(self, a: Position, b: Position) -> int:
        """Return what the ground adds to a step, which is the same in both directions."""
        tiles = self._grid.tiles
        return max(tiles[a].terrain.cost, tiles[b].terrain.cost)

    def _open_corner(self, tile: Position, dx: int, dy: int) -> bool:
        grid = self._grid
        beside = Position(tile.x + dx, tile.y, tile.level)
        ahead = Position(tile.x, tile.y + dy, tile.level)
        return (
            grid.standable(beside)
            and grid.standable(ahead)
            and edge_beside(tile, dx, 0) not in grid.barriers
            and edge_beside(tile, 0, dy) not in grid.barriers
            and edge_beside(beside, 0, dy) not in grid.barriers
            and edge_beside(ahead, dx, 0) not in grid.barriers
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
