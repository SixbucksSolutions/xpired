"""The current state of a map: its tiles, and the obstacles on and between them.

Obstacles matter to everybody else through the edges they are on. A crate is on the four
edges around its tile, so walls and crates share one set of rules.
"""

from collections.abc import Collection, Iterable
from dataclasses import replace
from typing import NamedTuple

from xpired.map_data import (
    DIRECTIONS,
    EXPLOSIONS,
    HIGH,
    HIGH_COVER,
    LOW,
    LOW_COVER,
    WEST_EDGE,
    Edge,
    MapData,
    ObstacleData,
    Position,
    TerrainType,
    edge_beside,
    edges_of,
    positions,
)

# People walk from one surface to the next as long as they meet within this height.
EASY_STEP = 2
# People climb a step up to this high like a low wall, and nobody gets over a higher one.
HIGHEST_STEP = LOW

# As tough as a plain wall.
RUBBLE_HP = 6


class Tile(NamedTuple):
    """Everything about one tile, put together from the separate lists of the map.

    `height` is that of the low side. The tile rises by `rise` toward the direction `up`.
    """

    terrain: TerrainType
    height: int
    up: int
    rise: int

    @property
    def middle(self) -> int:
        """How high somebody on this tile stands."""
        return self.height + self.rise // 2

    def toward(self, dx: int, dy: int) -> int:
        """Return how high the surface is at a side or a corner, named by the way to it."""
        up_x, up_y = DIRECTIONS[self.up]
        return self.middle + self.rise // 2 * (dx * up_x + dy * up_y)


class Barrier(NamedTuple):
    """What all obstacles on one edge add up to.

    `height` counts from the higher of the two surfaces there.
    """

    height: int
    crossable: bool
    owners: tuple[int, ...]


class Grid:
    """The current state of a map. Doors move, obstacles break and buildings can collapse."""

    def __init__(self, data: MapData) -> None:
        self.width = data.width
        self.height = data.height
        self.levels = len(data.levels)
        self.links = data.links
        self.tiles = _tiles_of(data)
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
        self._surfaces: dict[Edge, int | None] = {}
        self._measure()

    def _measure(self) -> None:
        """Work out everything that follows from the tiles, and place the obstacles on them."""
        self.floors = frozenset(at for at, tile in self.tiles.items() if tile.terrain.passable)
        self._surfaces.clear()
        self.steps = dict(self._find_steps())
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
                    if abs(step) > EASY_STEP:
                        yield edge_beside(tile, dx, dy), step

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
        """List the doors on the sides of a tile, whether they are open or closed."""
        sides = {edge_beside(tile, dx, dy) for dx, dy in DIRECTIONS}
        return tuple(
            obstacle.id
            for obstacle in self.obstacles.values()
            if obstacle.starts_open is not None and obstacle.edge in sides
        )

    def closed_doors_between(self, tile: Position, beside: Position) -> tuple[int, ...]:
        """List the doors somebody has to open to get from a tile to one beside it."""
        dx, dy = beside.x - tile.x, beside.y - tile.y
        if tile.level != beside.level or abs(dx) + abs(dy) != 1:
            return ()
        barrier = self.barriers.get(edge_beside(tile, dx, dy))
        owners = barrier.owners if barrier else ()
        return tuple(door for door in owners if self.obstacles[door].starts_open is not None)

    def weakened(self) -> list[int]:
        """List the buildings that have too few supports left to stand."""
        return [
            number
            for number, building in self.structures.items()
            if sum(support in self.obstacles for support in building.supports) < building.needs
        ]

    def collapse(self, number: int) -> tuple[ObstacleData, ...]:
        """Bring down a building and return the rubble that its last supports leave behind."""
        building = self.structures.pop(number)
        left = (self.obstacles[each] for each in building.supports if each in self.obstacles)
        rubble = {obstacle.id: _rubble_of(obstacle) for obstacle in left}
        above = {tile for tile in building.tiles if tile.level}
        self.tiles = {at: tile for at, tile in self.tiles.items() if at not in above}
        self.links = tuple(link for link in self.links if above.isdisjoint((link.a, link.b)))
        self.obstacles = {
            each: rubble.get(each, obstacle)
            for each, obstacle in self.obstacles.items()
            if each in rubble or each not in building.obstacles
        }
        self.obstacle_hp.update(dict.fromkeys(rubble, RUBBLE_HP))
        self.open_doors &= self.obstacles.keys()
        self._measure()
        return tuple(rubble.values())

    def standable(self, tile: Position) -> bool:
        return tile in self.floors and tile not in self.blocked

    def edge_height(self, edge: Edge, gone: Collection[int] = ()) -> int:
        """Return how far up an edge blocks sight, or would without some obstacles."""
        barrier = self.barriers.get(edge)
        if barrier is None:
            return 0
        if not gone:
            return barrier.height
        left = (self.obstacles[owner] for owner in barrier.owners if owner not in gone)
        return max((self._height_on(edge, obstacle) for obstacle in left), default=0)

    def surface_at(self, edge: Edge) -> int | None:
        """Return how high the ground or floor is at an edge: the higher of its two sides."""
        if edge not in self._surfaces:
            heights = (height for _, height in self._surfaces_at(edge))
            self._surfaces[edge] = max(heights, default=None)
        return self._surfaces[edge]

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
        ground = _cover_below(step)
        barrier = self.barriers.get(edge)
        if barrier is None:
            return ground, None
        owners = (self.obstacles[owner] for owner in barrier.owners)
        # The best cover stops a shot. When two protect equally well, a shot reaches whatever stands
        # on the attacker's side before a wall on the edge itself. Nobody can be in cover on a tile
        # with something on it, so whatever has tiles is on the attacker's side.
        cover, _, owner = min((-_cover_of(each, step), not each.tiles, each.id) for each in owners)
        return (-cover, owner) if -cover > ground else (ground, None)


def _rubble_of(support: ObstacleData) -> ObstacleData:
    """Return what is left of a wall or a pillar after its building collapsed."""
    return replace(
        support,
        kind="rubble",
        height=LOW,
        crossable=True,
        cover=LOW_COVER,
        hp=RUBBLE_HP,
        toughness=EXPLOSIONS,
        glass=False,
    )


def _cover_below(step: int) -> int:
    """Return the cover for somebody next to ground that is higher by `step`."""
    if step >= HIGH:
        return HIGH_COVER
    return LOW_COVER if step > EASY_STEP else 0


def _cover_of(obstacle: ObstacleData, step: int) -> int:
    """Return the cover for somebody whose neighbor tile is higher by `step`.

    Down in a ditch, an obstacle protects only with the part that sticks out.
    """
    if step < 0 and obstacle.tiles:
        return min(obstacle.cover, _cover_below(obstacle.height + step))
    return obstacle.cover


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
    terrain = {kind.letter: kind for kind in data.terrain}
    slopes = {Position(x, y, level): (up, rise) for x, y, level, up, rise in data.slopes}
    return dict(_tiles_on(data, terrain, slopes))


def _tiles_on(
    data: MapData, terrain: dict[str, TerrainType], slopes: dict[Position, tuple[int, int]]
) -> Iterable[tuple[Position, Tile]]:
    for number, level in enumerate(data.levels):
        for at, letter in positions(level, number):
            up, rise = slopes.get(at, (0, 0))
            yield at, Tile(terrain[letter], level.heights[at.y][at.x], up, rise)
