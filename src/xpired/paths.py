"""Movement: where a unit can go from a tile, and what it costs."""

import heapq
from collections.abc import Iterable

from xpired.grid import Grid
from xpired.map_data import DIAGONALS, DIRECTIONS, Edge, Position, edge_beside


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
        """List the tiles one step away, also by a ladder or stairs, each with its movement cost."""
        cached = self._neighbors.get(tile)
        if cached is None:
            cached = self._neighbors[tile] = tuple(self._find_neighbors(tile))
        return cached

    def _find_neighbors(self, tile: Position) -> Iterable[tuple[Position, int]]:
        grid = self._grid
        for dx, dy in DIRECTIONS:
            target = Position(tile.x + dx, tile.y + dy, tile.level)
            if grid.standable(target):
                step = self._cost_over(edge_beside(tile, dx, dy))
                if step is not None:
                    yield target, step + self._extra(tile, target)
        for dx, dy in DIAGONALS:
            target = Position(tile.x + dx, tile.y + dy, tile.level)
            if grid.standable(target) and self._open_corner(tile, dx, dy):
                yield target, grid.rules.diagonal_cost + self._extra(tile, target)
        for target, cost in self._links.get(tile, ()):
            if grid.standable(target):
                yield target, cost + self._extra(tile, target)

    def _cost_over(self, edge: Edge) -> int | None:
        """Return the cost of a step across an edge, or None if nobody gets across.

        A low wall and a step in the ground on the same edge are too high together.
        """
        rules = self._grid.rules
        barrier = self._grid.barriers.get(edge)
        step = abs(self._grid.steps.get(edge, 0))
        if barrier is None:
            if step > rules.highest_step:
                return None
            return rules.vault_cost if step else rules.step_cost
        return rules.vault_cost if barrier.crossable and not step else None

    def _extra(self, a: Position, b: Position) -> int:
        """Return what the ground adds to a step, which is the same in both directions."""
        return max(self._grid.terrain_at(a).cost, self._grid.terrain_at(b).cost)

    def _open_corner(self, tile: Position, dx: int, dy: int) -> bool:
        grid = self._grid
        beside = Position(tile.x + dx, tile.y, tile.level)
        ahead = Position(tile.x, tile.y + dy, tile.level)
        return (
            grid.standable(beside)
            and grid.standable(ahead)
            and self._open(edge_beside(tile, dx, 0))
            and self._open(edge_beside(tile, 0, dy))
            and self._open(edge_beside(beside, 0, dy))
            and self._open(edge_beside(ahead, dx, 0))
        )

    def _open(self, edge: Edge) -> bool:
        return edge not in self._grid.barriers and edge not in self._grid.steps

    def step_cost(self, start: Position, end: Position) -> int | None:
        return next((cost for tile, cost in self.neighbors(start) if tile == end), None)

    def reach(
        self,
        start: Position,
        budget: int | None = None,
        avoid: frozenset[Position] = frozenset(),
    ) -> dict[Position, tuple[int, Position | None]]:
        """Map each reachable tile to its cost and the tile before it on a cheapest path.

        Of several such tiles before it, the one that is cheapest to get to counts, and then the
        first position. No path costs more than the budget or enters a tile to avoid.
        """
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
