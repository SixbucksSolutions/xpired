"""The current state of a map: its tiles, and the obstacles on and between them.

Obstacles matter to everybody else through the edges they are on. A crate is on the four
edges around its tile, so walls and crates share one set of rules.
"""

from collections.abc import Collection, Iterable
from dataclasses import replace
from typing import NamedTuple

from xpired.map_data import (
    DIRECTIONS,
    WEST_EDGE,
    Edge,
    MapData,
    ObstacleData,
    Position,
    TerrainType,
    Tile,
    distance_squared,
    edge_beside,
    edges_of,
)
from xpired.rules import Rules


class Barrier(NamedTuple):
    """What all obstacles on one edge add up to.

    `height` counts from the higher of the two surfaces there.
    """

    height: int
    crossable: bool
    owners: tuple[int, ...]


class Grid:
    """The current state of a map. Doors move, obstacles break and buildings can collapse."""

    def __init__(self, data: MapData, rules: Rules) -> None:
        self.rules = rules
        self.width = data.width
        self.height = data.height
        self.links = data.links
        self.terrain = {kind.letter: kind for kind in data.terrain}
        self.tiles = _tiles_of(data)
        self.levels = 1 + max((at.level for at in self.tiles), default=0)
        # The buildings that still stand, by their number in the map's list.
        self.structures = dict(enumerate(data.structures))
        self.obstacles = {obstacle.id: obstacle for obstacle in data.obstacles}
        self.obstacle_hp = {obstacle.id: obstacle.hp for obstacle in data.obstacles}
        self.edges_of = {obstacle.id: tuple(edges_of(obstacle)) for obstacle in data.obstacles}
        self.open_doors = {obstacle.id for obstacle in data.obstacles if obstacle.starts_open}
        self.blocked: set[Position] = set()
        self.barriers: dict[Edge, Barrier] = {}
        self.floors: frozenset[Position] = frozenset()
        # Where two surfaces meet at heights too far apart to walk across: how much higher the one
        # to the east or south of the edge is.
        self.steps: dict[Edge, int] = {}
        self._heights: dict[int, tuple[int, ...]] = {}
        # How high the walls beside a hole in a floor stand, where neither side has a tile.
        self._beside_holes: dict[Edge, int] = {}
        self._measure()

    def _measure(self) -> None:
        """Work out everything that follows from the tiles, and place the obstacles on them."""
        self.floors = frozenset(at for at in self.tiles if self.terrain_at(at).passable)
        self.steps = dict(self._find_steps())
        self._beside_holes = dict(self._find_walls_beside_holes())
        self._heights = {
            obstacle.id: tuple(
                self._height_on(edge, obstacle) for edge in self.edges_of[obstacle.id]
            )
            for obstacle in self.obstacles.values()
        }
        self._place_obstacles()

    def _find_steps(self) -> Iterable[tuple[Edge, int]]:
        for tile in self.tiles:
            for dx, dy in ((-1, 0), (0, -1)):
                beside = Position(tile.x + dx, tile.y + dy, tile.level)
                if beside in self.tiles:
                    step = self.step_between(beside, tile)
                    if abs(step) > self.rules.easy_step:
                        yield edge_beside(tile, dx, dy), step

    def _find_walls_beside_holes(self) -> Iterable[tuple[Edge, int]]:
        """List the walls without a tile beside them, each as high as the nearest level tile."""
        for obstacle in self.obstacles.values():
            edge = obstacle.edge
            if edge and not any(True for _ in self._surfaces_at(edge)):
                level = [
                    at
                    for at, tile in self.tiles.items()
                    if at.level == edge.level and not tile.rise
                ]
                if level:
                    corner = Position(edge.x, edge.y, edge.level)
                    nearest = min(level, key=lambda at: (distance_squared(at, corner), at))
                    yield edge, self.tiles[nearest].height

    def _place_obstacles(self) -> None:
        """Work out which edges and tiles are blocked."""
        self.blocked.clear()
        self.barriers.clear()
        for obstacle in self.obstacles.values():
            if obstacle.id in self.open_doors:
                continue
            self.blocked.update(obstacle.tiles)
            edges, heights = self.edges_of[obstacle.id], self._heights[obstacle.id]
            for edge, height in zip(edges, heights, strict=True):
                self.barriers[edge] = _with(self.barriers.get(edge), obstacle, height)

    def _height_on(self, edge: Edge, obstacle: ObstacleData) -> int:
        """Return how far an obstacle sticks up above the higher surface at an edge.

        Whatever has tiles stands on them, and so a log in a ditch may not stick up at all.
        """
        surfaces = dict(self._surfaces_at(edge))
        own = [height for tile, height in surfaces.items() if tile in obstacle.tiles]
        depth = max(surfaces.values()) - own[0] if own else 0
        return max(0, obstacle.height - depth)

    def damage(self, obstacle_id: int, amount: int) -> int:
        """Damage an obstacle, remove it at zero and return what it has left."""
        left = max(0, self.obstacle_hp[obstacle_id] - amount)
        self.obstacle_hp[obstacle_id] = left
        if left == 0:
            del self.obstacles[obstacle_id]
            self.open_doors.discard(obstacle_id)
            self._place_obstacles()
        return left

    def use_door(self, door: int) -> bool:
        """Open a closed door or close an open one, and say whether it is open now."""
        self.open_doors ^= {door}
        self._place_obstacles()
        return door in self.open_doors

    def can_swing(self, door: int, taken: Collection[Position]) -> bool:
        """Say whether a door has room to move when somebody stands on each of the taken tiles."""
        space = self.obstacles[door].swings_into
        return space is None or (self.standable(space) and space not in taken)

    def doors_beside(self, tile: Position) -> tuple[int, ...]:
        """List the doors on the sides of a tile, open or closed, in the order of their IDs."""
        sides = {edge_beside(tile, dx, dy) for dx, dy in DIRECTIONS}
        doors = (
            obstacle.id
            for obstacle in self.obstacles.values()
            if obstacle.starts_open is not None and obstacle.edge in sides
        )
        return tuple(sorted(doors))

    def closed_doors_between(self, tile: Position, beside: Position) -> tuple[int, ...]:
        """List the doors somebody has to open to get from a tile to one beside it, by their IDs."""
        dx, dy = beside.x - tile.x, beside.y - tile.y
        if tile.level != beside.level or abs(dx) + abs(dy) != 1:
            return ()
        barrier = self.barriers.get(edge_beside(tile, dx, dy))
        owners = barrier.owners if barrier else ()
        doors = (door for door in owners if self.obstacles[door].starts_open is not None)
        return tuple(sorted(doors))

    def weakened(self) -> list[int]:
        """List the buildings that have too few supports left to stand."""
        return [
            number
            for number, building in self.structures.items()
            if sum(support in self.obstacles for support in building.supports) < building.needs
        ]

    def collapse(self, number: int) -> tuple[ObstacleData, ...]:
        """Bring down a building and return what is left of its last supports, by their IDs."""
        building = self.structures.pop(number)
        left = (
            self.obstacles[each] for each in sorted(building.supports) if each in self.obstacles
        )
        rubble = {obstacle.id: _rubble_of(obstacle, self.rules) for obstacle in left}
        above = {tile for tile in building.tiles if tile.level}
        self.tiles = {at: tile for at, tile in self.tiles.items() if at not in above}
        self.links = tuple(link for link in self.links if above.isdisjoint((link.a, link.b)))
        self.obstacles = {
            each: rubble.get(each, obstacle)
            for each, obstacle in self.obstacles.items()
            if each in rubble or each not in building.obstacles
        }
        self.obstacle_hp.update(dict.fromkeys(rubble, self.rules.rubble_hp))
        self.open_doors &= self.obstacles.keys()
        self._measure()
        return tuple(rubble.values())

    def terrain_at(self, tile: Position) -> TerrainType:
        return self.terrain[self.tiles[tile].terrain]

    def standable(self, tile: Position) -> bool:
        return tile in self.floors and tile not in self.blocked

    def edge_height(self, edge: Edge) -> int:
        """Return how far up an edge blocks sight."""
        barrier = self.barriers.get(edge)
        return barrier.height if barrier else 0

    def surface_at(self, edge: Edge) -> int | None:
        """Return how high the ground or floor is at an edge: the higher of its two sides.

        A wall beside a hole in a floor has no floor on either side, but it still stands there.
        """
        found = (height for _, height in self._surfaces_at(edge))
        return max(found, default=self._beside_holes.get(edge))

    def _surfaces_at(self, edge: Edge) -> Iterable[tuple[Position, int]]:
        """List the tiles beside an edge, each with the height of its surface there."""
        x, y, level, axis = edge
        dx, dy = (1, 0) if axis == WEST_EDGE else (0, 1)
        for tile, side in ((Position(x, y, level), -1), (Position(x - dx, y - dy, level), 1)):
            if tile in self.tiles:
                yield tile, self.tiles[tile].toward(dx * side, dy * side)

    def step_between(self, tile: Position, beside: Position) -> int:
        """Return how much higher the tile beside this one starts, or below 0 if it is lower."""
        dx, dy = beside.x - tile.x, beside.y - tile.y
        return self.tiles[beside].toward(-dx, -dy) - self.tiles[tile].toward(dx, dy)

    def cover_around(self, tile: Position) -> tuple[int, ...]:
        """Return the cover to the north, east, south and west of a tile."""
        return tuple(self._cover_beside(tile, dx, dy)[0] for dx, dy in DIRECTIONS)

    def cover(self, tile: Position, attacker: Position) -> tuple[int, int | None]:
        """Return the best cover between a tile and an attacker, and the ID of what gives it.

        The ground has no ID, so there is none when somebody stands below a step or a cliff.
        """
        best: tuple[int, int | None] = (0, None)
        for dx, dy in DIRECTIONS:
            if dx * (attacker.x - tile.x) + dy * (attacker.y - tile.y) > 0:
                found = self._cover_beside(tile, dx, dy)
                if found[0] > best[0]:
                    best = found
        return best

    def _cover_beside(self, tile: Position, dx: int, dy: int) -> tuple[int, int | None]:
        """Return the cover on one side of a tile. Nothing can damage the ground, so it is first."""
        edge = edge_beside(tile, dx, dy)
        step = self.steps.get(edge, 0)
        step = step if dx + dy > 0 else -step
        ground = self._cover_below(step)
        barrier = self.barriers.get(edge)
        if barrier is None:
            return ground, None
        owners = (self.obstacles[owner] for owner in barrier.owners)
        # The best cover stops a shot. When two protect equally well, a shot reaches whatever stands
        # on the attacker's side before a wall on the edge itself. Nobody can be in cover on a tile
        # with something on it, so whatever has tiles is on the attacker's side.
        cover, _, owner = min(
            (-self._cover_of(each, step), not each.tiles, each.id) for each in owners
        )
        return (-cover, owner) if -cover > ground else (ground, None)

    def _cover_below(self, step: int) -> int:
        """Return the cover for somebody next to ground that is higher by `step`."""
        rules = self.rules
        if step >= rules.cliff_height:
            return rules.high_cover
        return rules.low_cover if step > rules.easy_step else 0

    def _cover_of(self, obstacle: ObstacleData, step: int) -> int:
        """Return the cover for somebody whose neighbor tile is higher by `step`.

        Down in a ditch, an obstacle protects only with the part that sticks out.
        """
        if step < 0 and obstacle.tiles:
            return min(obstacle.cover, self._cover_below(obstacle.height + step))
        return obstacle.cover


def _rubble_of(support: ObstacleData, rules: Rules) -> ObstacleData:
    """Return what is left of a wall or a pillar after its building collapsed."""
    return replace(
        support,
        kind="rubble",
        height=rules.rubble_height,
        crossable=True,
        cover=rules.low_cover,
        hp=rules.rubble_hp,
        toughness=rules.rubble_toughness,
        glass=False,
    )


def _with(barrier: Barrier | None, obstacle: ObstacleData, height: int) -> Barrier:
    """Add an obstacle, which is this high there, to what is already on an edge."""
    if barrier is None:
        return Barrier(height, obstacle.crossable, (obstacle.id,))
    return Barrier(
        max(barrier.height, height),
        barrier.crossable and obstacle.crossable,
        (*barrier.owners, obstacle.id),
    )


def _tiles_of(data: MapData) -> dict[Position, Tile]:
    """Return the tiles by position, or raise an error if one of them cannot be there."""
    letters = {kind.letter for kind in data.terrain}
    tiles: dict[Position, Tile] = {}
    for tile in data.tiles:
        at = tile.position
        if at in tiles:
            raise ValueError(f"The map has two tiles at {tuple(at)}.")
        if not (0 <= at.x < data.width and 0 <= at.y < data.height and at.level >= 0):
            raise ValueError(f"The tile at {tuple(at)} is outside the map.")
        if tile.terrain not in letters:
            raise ValueError(f"The tile at {tuple(at)} has the unknown terrain {tile.terrain!r}.")
        tiles[at] = tile
    return tiles
