"""Movement: where a unit can go from a tile, and what it costs.

The rules are in docs/rules.md#movement.
"""

import heapq
from collections.abc import Iterable

from xpired.grid import Grid
from xpired.map_data import DIAGONALS, DIRECTIONS, Edge, Position, edge_beside


class Paths:
    def __init__(self, grid: Grid) -> None:
        self._grid = grid
        self._links: dict[Position, list[tuple[Position, int]]] = {}
        for link in grid.links:
            self._links.setdefault(link.a, []).append((link.b, link.cost))
            self._links.setdefault(link.b, []).append((link.a, link.cost))
        self._neighbors: dict[Position, tuple[tuple[Position, int], ...]] = {}

    def forget(self) -> None:
        self._neighbors.clear()

    def neighbors(self, tile: Position) -> tuple[tuple[Position, int], ...]:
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
        rules = self._grid.rules
        barrier = self._grid.barriers.get(edge)
        step = abs(self._grid.steps.get(edge, 0))
        if barrier is None:
            if step > rules.highest_step:
                return None
            return rules.vault_cost if step else rules.step_cost
        # People get over a low wall or up a step, but not over a low wall on top of a step.
        return rules.vault_cost if barrier.crossable and not step else None

    def _extra(self, a: Position, b: Position) -> int:
        return max(self._grid.terrain_at(a).cost, self._grid.terrain_at(b).cost)

    def _open_corner(self, tile: Position, dx: int, dy: int) -> bool:
        """Say whether a diagonal step is possible.

        Four tiles meet at that corner. The other two have to be free to stand on, and nothing may
        be on any of the four edges between them. So nobody squeezes past the end of a wall.
        """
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
        """Find the cheapest way from a tile to every tile that somebody can get to.

        Each tile comes with its cost and with the tile before it on the way. To get the whole way,
        go back from tile to tile until the start, which has None. No way costs more than `budget`
        or enters a tile in `avoid`.

        This is Dijkstra's algorithm: go on from the cheapest tile found so far, and note for each
        neighbor what it costs to come from here, if that is cheaper than what was known. A step
        never costs less than 0, so nothing found later can make the tile in hand any cheaper. A
        plain queue would find the ways with the fewest steps, but a longer way over easy ground
        can cost less. https://en.wikipedia.org/wiki/Dijkstra%27s_algorithm

        Often several ways cost the same, and both sim engines have to take the same one. The tile
        before counts that is the cheapest to get to, and of equally cheap ones the first position.
        Two details below see to that: the heap sorts by cost and then by position, and a way that
        costs just as much does not replace the one that was there first.
        """
        found: dict[Position, tuple[int, Position | None]] = {start: (0, None)}
        queue = [(0, start)]
        while queue:
            cost, tile = heapq.heappop(queue)
            # `heapq` cannot change an entry. When a cheaper way to a tile turns up, the tile goes
            # in a second time, and this skips the old entry.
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
