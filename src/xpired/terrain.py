"""Builds a different map for every seed.

The outdoors comes from the dice and the buildings are drawn by hand. Everything is
first laid out with the soldiers at the bottom and the aliens at the top. The finished
map is then turned or mirrored, so a battle can start from any side.

The sim engine in Rust has to make the same maps. So both roll the dice for the same questions in
the same order. A roll MUST move in both of them or not at all, even where the map would look
just as good.
"""

import heapq
from collections.abc import Callable, Iterable, Sequence
from math import isqrt
from typing import NamedTuple

from xpired.battle_map import BattleMap
from xpired.dice import Dice
from xpired.drawing import (
    ALIEN,
    BLOCKS,
    CREEK,
    CROPS,
    DITCH,
    DOORS,
    FORD,
    JOINT,
    LADDER,
    LEVEL,
    NOTHING,
    SIDEWAYS,
    SOLDIER,
    WALLS,
    WATER,
    WAYS,
    Building,
    Storey,
    places,
    to_map,
    turn,
    turn_relief,
    turn_storey,
)
from xpired.map_data import DIRECTIONS, MapData, Position, distance_squared
from xpired.places.place import SAME, Place
from xpired.places.theme import Theme
from xpired.themes import THEMES

# How many rows at the top and at the bottom are kept free of buildings, streams and creeks. Streets
# can run through them, and so can the canals that take their place.
START_DEPTH = 4
SOLDIERS = 4
ALIENS = 5

# Nobody should see an enemy before the first move, and aliens see 11 tiles.
SAFE_DISTANCE = 13
# The way to the enemy may cost this many times as much as a straight walk.
LONGEST_DETOUR = 2
# How far a unit on its way to the enemy may be from cover, in movement points.
NEAR_COVER = 6

# Buildings at most this many tiles apart look as if they belong together.
NEIGHBORS = 4
# How many places to try when there may be no room for one.
TRIES = 5
# How many maps choose the first building after the main place only from those with several floors,
# in percent. Others get one by chance.
TALL = 35
# At most one layout in ten is thrown away, so this many in a row means a drawing is broken.
MOST_LAYOUTS = 50
# How many tiles of a street get something parked on them, in percent. Those with something right
# beside them already stay empty.
PARKED = 14
# What each tile under a street costs water, on top of the 1 to 9 that every tile costs.
UNDER_STREET = 20
# How many footbridges cross a canal that takes the place of a street, where there is room.
BRIDGES = 3

type Tile = tuple[int, int]


class Terrain(NamedTuple):
    map: MapData
    soldiers: tuple[Position, ...]
    aliens: tuple[Position, ...]


class _Box(NamedTuple):
    """A rectangle of tiles. The right and bottom ones are still part of it."""

    left: int
    top: int
    right: int
    bottom: int

    def gap(self, other: _Box) -> int:
        """Return how many tiles are between two boxes. It is below 0 when they overlap."""
        across = max(self.left - other.right, other.left - self.right)
        down = max(self.top - other.bottom, other.top - self.bottom)
        return max(across, down) - 1

    def tiles(self, around: int = 0) -> Iterable[Tile]:
        """Return the tiles inside and up to a distance around it, row by row."""
        for y in range(self.top - around, self.bottom + around + 1):
            for x in range(self.left - around, self.right + around + 1):
                yield x, y


class _Site(NamedTuple):
    """Where a building stands, and how it faces."""

    place: Place
    rows: list[str]
    ground: list[str]
    roof: list[str]
    relief: list[str]
    upper: list[Storey]
    box: _Box


class _Land:
    """A map while it is being laid out."""

    def __init__(self, dice: Dice, theme: Theme, width: int, height: int) -> None:
        self.dice = dice
        self.theme = theme
        self.width = width
        self.height = height
        self.ground = [[theme.ground] * width for _ in range(height)]
        self.relief = [[LEVEL] * width for _ in range(height)]
        self.marks = [[" "] * (2 * width + 1) for _ in range(2 * height + 1)]
        # Tiles that must stay open, such as the ones around a building.
        self.kept: set[Tile] = set()
        self.sites: list[_Site] = []
        # Straight streets, with the pavement on both sides.
        self.streets: list[_Box] = []

    def tiles(self) -> Iterable[Tile]:
        return ((x, y) for y in range(self.height) for x in range(self.width))

    def inside(self, tile: Tile) -> bool:
        return 0 <= tile[0] < self.width and 0 <= tile[1] < self.height

    def mark(self, tile: Tile) -> str:
        return self.marks[2 * tile[1] + 1][2 * tile[0] + 1]

    def free(self, tile: Tile) -> bool:
        """Say whether something solid may be put on a tile."""
        x, y = tile
        return (
            self.inside(tile)
            and tile not in self.kept
            and self.ground[y][x] in (self.theme.ground, CROPS)
            and self.mark(tile) == " "
        )

    def on_street(self, tile: Tile) -> bool:
        """Say whether a tile is part of a straight street, including its pavement."""
        x, y = tile
        return any(
            left <= x <= right and top <= y <= bottom for left, top, right, bottom in self.streets
        )

    def put(self, tile: Tile, mark: str) -> None:
        self.marks[2 * tile[1] + 1][2 * tile[0] + 1] = mark

    def chance(self, percent: int) -> bool:
        return self.dice.roll(1, 100) <= percent

    def pick[T](self, options: Sequence[T]) -> T:
        return options[self.dice.roll(0, len(options) - 1)]

    def shuffled[T](self, items: Iterable[T]) -> list[T]:
        order = list(items)
        for last in range(len(order) - 1, 0, -1):
            other = self.dice.roll(0, last)
            order[last], order[other] = order[other], order[last]
        return order

    def wander(
        self,
        starts: Iterable[Tile],
        ends: set[Tile],
        cost: Callable[[Tile], int | None],
        *,
        winding: bool = True,
    ) -> list[Tile]:
        """Find the cheapest way, and list it from its end. It is empty when there is none.

        A `winding` way rolls for how hard each tile is, row by row. `cost` adds to the price of a
        tile, or rules it out by returning None.

        Of ways that cost the same, the one wins whose last tile comes first by X and then Y. The
        same goes for the tile before each tile.
        """
        rough = {tile: self.dice.roll(1, 9) if winding else 5 for tile in self.tiles()}
        queue: list[tuple[int, Tile, Tile | None]] = [
            (0, tile, None) for tile in starts if cost(tile) is not None
        ]
        heapq.heapify(queue)
        came_from: dict[Tile, Tile | None] = {}
        while queue:
            total, tile, before = heapq.heappop(queue)
            if tile in came_from:
                continue
            came_from[tile] = before
            if tile in ends:
                way = [tile]
                while (step := came_from[way[-1]]) is not None:
                    way.append(step)
                return way
            for dx, dy in DIRECTIONS:
                beside = (tile[0] + dx, tile[1] + dy)
                if beside in rough and beside not in came_from:
                    extra = cost(beside)
                    if extra is not None:
                        heapq.heappush(queue, (total + rough[beside] + extra, beside, tile))
        return []


def _spots(land: _Land, place: Place) -> list[_Site]:
    """Turn a place in a random way, and list where it fits then, row by row."""
    way = land.dice.roll(0, WAYS - 1)
    rows, ground, roof = (turn(part, way) for part in (place.rows, place.ground, place.roof))
    relief = turn_relief(place.relief, way)
    upper = [turn_storey(storey, way) for storey in place.upper]
    wide, tall = len(rows[0]) // 2, len(rows) // 2
    boxes = (
        _Box(left, top, left + wide - 1, top + tall - 1)
        for top in range(START_DEPTH, land.height - START_DEPTH - tall + 1)
        for left in range(1, land.width - wide)
    )
    return [
        _Site(place, rows, ground, roof, relief, upper, box)
        for box in boxes
        if all(box.gap(other.box) > 1 for other in land.sites)
        and all(box.gap(street) >= 0 for street in land.streets)
    ]


def _build(land: _Land, site: _Site) -> None:
    land.sites.append(site)
    land.kept.update(site.box.tiles(around=1))
    for (x, y), letter in zip(site.box.tiles(), "".join(site.ground), strict=True):
        if letter != SAME:
            land.ground[y][x] = letter
    for (x, y), letter in zip(site.box.tiles(), "".join(site.relief), strict=True):
        land.relief[y][x] = letter
    for row, line in enumerate(site.rows):
        for column, mark in enumerate(line):
            joint = mark == JOINT and row % 2 != column % 2
            solid = mark in WALLS or mark in BLOCKS or mark == LADDER
            if joint or (solid and (row % 2 or column % 2)):
                land.marks[2 * site.box.top + row][2 * site.box.left + column] = mark


def _add_main_place(land: _Land) -> None:
    """Build the place that names the map, on one of the third of all spots nearest the middle."""
    middle = Position(land.width // 2, land.height // 2, 0)

    def off_center(site: _Site) -> int:
        left, top, right, bottom = site.box
        return distance_squared(Position((left + right) // 2, (top + bottom) // 2, 0), middle)

    spots = sorted(_spots(land, land.pick(land.theme.main)), key=off_center)
    _build(land, land.pick(spots[: max(1, len(spots) // 3)]))


def _add_streets(land: _Land) -> None:
    """Lay a straight street past the main place, and sometimes another one across it."""
    left, top, right, bottom = land.sites[0].box
    # Each street is two tiles wide and has pavement on both sides.
    across = [
        _Box(0, first, land.width - 1, first + 3)
        for first in (top - 4, bottom + 1)
        if START_DEPTH - 2 <= first <= land.height - START_DEPTH - 2
    ]
    down = [
        _Box(first, 0, first + 3, land.height - 1)
        for first in (left - 4, right + 1)
        if 0 <= first <= land.width - 4
    ]
    ways = [options for options in (across, down) if options]
    if len(ways) > 1 and land.chance(50):
        ways = [land.pick(ways)]
    land.streets = [land.pick(options) for options in ways]
    for street in land.streets:
        for x, y in street.tiles():
            land.ground[y][x] = land.theme.path
    lanes = [
        _Box(left, top + 1, right, bottom - 1)
        if right - left > bottom - top
        else _Box(left + 1, top, right - 1, bottom)
        for left, top, right, bottom in land.streets
    ]
    for lane in lanes:
        for x, y in lane.tiles():
            land.ground[y][x] = land.theme.road
            land.kept.add((x, y))
    if land.theme.road == WATER:
        for lane in lanes:
            _add_bridges(land, lane, [other for other in lanes if other != lane])


def _add_bridges(land: _Land, canal: _Box, others: list[_Box]) -> None:
    """Lay footbridges with a low wall on both sides over a canal, away from other canals."""
    flat = canal.right - canal.left > canal.bottom - canal.top
    length = canal.right + 1 if flat else canal.bottom + 1
    part = length // BRIDGES
    for number in range(BRIDGES):
        ways = [
            _Box(at, canal.top, at, canal.bottom) if flat else _Box(canal.left, at, canal.right, at)
            for at in range(number * part + 1, (number + 1) * part - 1)
        ]
        open_ways = [way for way in ways if all(way.gap(other) > 0 for other in others)]
        for x, y in land.pick(open_ways).tiles() if open_ways else ():
            land.ground[y][x] = land.theme.path
            for side in (0, 2):
                row, column = (2 * y + 1, 2 * x + side) if flat else (2 * y + side, 2 * x + 1)
                land.marks[row][column] = "s"


def _add_buildings(land: _Land) -> None:
    tall = land.chance(TALL)
    for number in range(land.dice.roll(*land.theme.more_places)):
        used = [site.place for site in land.sites]
        unused = [place for place in land.theme.others if place not in used]
        if tall and number == 0:
            # It comes first, while there is still room for it.
            unused = [place for place in unused if place.upper] or unused
        # Big places often have no room left, so try a few before giving up.
        tries = (_spots(land, place) for place in land.shuffled(unused)[:TRIES])
        spots = next((found for found in tries if found), None)
        if spots is None:
            return
        # Most buildings stand along a street or close to another one, like the parts of a farm.
        beside = land.streets or [site.box for site in land.sites]
        near = 1 if land.streets else NEIGHBORS
        if land.chance(65):
            spots = [spot for spot in spots if min(map(spot.box.gap, beside)) <= near] or spots
        _build(land, land.pick(spots))


def _winding_way(land: _Land) -> list[Tile]:
    """Find a way for water from one side of the map to the other, around the buildings.

    It may go under a street. The street then stays as it is, like a bridge.
    """
    rows = range(START_DEPTH, land.height - START_DEPTH - 1)

    def cost(tile: Tile) -> int | None:
        if land.on_street(tile):
            return UNDER_STREET
        return None if tile in land.kept or tile[1] not in rows else 0

    way = land.wander([(0, land.pick(rows))], {(land.width - 1, y) for y in rows}, cost)
    # Water that is out of sight for more than a third of its way is not worth having.
    return way if 3 * sum(map(land.on_street, way)) <= len(way) else []


def _add_creek(land: _Land) -> bool:
    """Run a creek over the land, and say whether there was room. `_dig_ditches` lowers it later."""
    way = _winding_way(land)
    for x, y in way:
        if not land.on_street((x, y)):
            land.ground[y][x] = CREEK
    return bool(way)


def _dig_ditches(land: _Land) -> None:
    """Lower the bed of a creek, except where a road or a path crosses it on a culvert."""
    for x, y in land.tiles():
        if land.ground[y][x] == CREEK:
            land.relief[y][x] = DITCH


def _add_stream(land: _Land) -> bool:
    """Run a stream that nobody can wade through, with places to cross it.

    Say whether there was room for it.
    """
    way = _winding_way(land)
    wet: set[Tile] = set()
    for x, y in way:
        for tile in ((x, y), (x, y + 1)):
            if tile not in land.kept and not land.on_street(tile):
                land.ground[tile[1]][tile[0]] = WATER
                wet.add(tile)
    # This is rolled even when there is no stream.
    crossings = land.dice.roll(2, 3)
    part = land.width // crossings
    for number in range(crossings if way else 0):
        left = number * part + land.dice.roll(1, part - 3)
        for x in (left, left + 1):
            for y in range(land.height):
                if (x, y) in wet:
                    land.ground[y][x] = FORD
                    land.kept.update({(x, y - 1), (x, y), (x, y + 1)})
    return bool(way)


def _covered(site: _Site) -> dict[Tile, str]:
    """Return the tiles under the roof of a building, each with the letter of that roof."""
    above = zip(site.box.tiles(), "".join(site.roof), strict=True)
    return {tile: letter for tile, letter in above if letter != NOTHING}


def _buildings(land: _Land, way: int) -> Iterable[Building]:
    """Return every building, turned like the finished map. A place without a roof is not one."""
    for site in land.sites:
        if _covered(site):
            upper = [
                turn_storey(
                    Storey(
                        _spread(land, site, marks, scale=2),
                        _spread(land, site, relief),
                        _spread(land, site, roof),
                    ),
                    way,
                )
                for marks, relief, roof in site.upper
            ]
            roof = turn(_spread(land, site, site.roof), way)
            yield Building(site.place.name, roof, upper)


def _spread(land: _Land, site: _Site, drawing: Sequence[str], scale: int = 1) -> list[str]:
    """Put a drawing of one building on an empty one of the whole map.

    The `scale` is 2 for a drawing with edges, which has one more row and column.
    """
    edge = scale - 1
    left, top = scale * site.box.left, scale * site.box.top
    width = scale * land.width + edge
    blank = NOTHING * width
    middle = [(NOTHING * left + row).ljust(width) for row in drawing]
    below = scale * land.height + edge - top - len(drawing)
    return [*[blank] * top, *middle, *[blank] * below]


def _doorsteps(land: _Land, site: _Site) -> list[Tile]:
    """Return the tiles right outside the doors and gaps of a building."""
    steps: list[Tile] = []
    covered = _covered(site)
    for x, y in site.box.tiles():
        if (x, y) in covered:
            for dx, dy in DIRECTIONS:
                beside = (x + dx, y + dy)
                opening = land.marks[2 * y + 1 + dy][2 * x + 1 + dx] in {" ", *DOORS}
                if opening and beside not in covered:
                    steps.append(beside)
    return steps


def _add_roads(land: _Land) -> None:
    """Make sure a road crosses the map, and lead a path to it from every house."""
    built = {tile for site in land.sites for tile in site.box.tiles()}

    def cost(tile: Tile) -> int | None:
        x, y = tile
        if tile in built:
            return None
        return {FORD: 5, CREEK: 15, WATER: 40}.get(land.ground[y][x], 0)

    def pave(starts: Iterable[Tile], ends: set[Tile], surface: str) -> None:
        way = land.wander(starts, ends, cost, winding=not land.streets)
        for x, y in way:
            if land.ground[y][x] != land.theme.road:
                land.ground[y][x] = surface
        land.kept.update(way)

    rows = range(START_DEPTH - 1, land.height - START_DEPTH + 1)
    columns = range(2, land.width - 2)
    if not land.streets and land.chance(50):
        pave([(0, land.pick(rows))], {(land.width - 1, land.pick(rows))}, land.theme.road)
    elif not land.streets:
        pave([(land.pick(columns), 0)], {(land.pick(columns), land.height - 1)}, land.theme.road)
    for site in land.sites:
        road = {(x, y) for x, y in land.tiles() if land.ground[y][x] == land.theme.road}
        pave(_doorsteps(land, site), road, land.theme.path)


def _add_field(land: _Land) -> None:
    """Plant a field, with something such as a hedge or a stone wall around most of it."""
    wide, tall = land.dice.roll(5, 9), land.dice.roll(4, 7)
    left, top = land.dice.roll(0, land.width - wide), land.dice.roll(1, land.height - tall - 1)
    field = {(x, y) for y in range(top, top + tall) for x in range(left, left + wide)}
    planted = {
        tile
        for tile in field
        if land.free(tile) and land.ground[tile[1]][tile[0]] == land.theme.ground
    }
    if len(planted) * 10 < len(field) * 7:
        return
    for x, y in planted:
        land.ground[y][x] = CROPS
    border = land.pick(land.theme.borders)
    # Every open side rolls the dice, so the order counts: column by column.
    for x, y in sorted(planted):
        for dx, dy in DIRECTIONS:
            beside = (x + dx, y + dy)
            if beside not in field and land.free(beside) and land.chance(80):
                land.marks[2 * y + 1 + dy][2 * x + 1 + dx] = border


def _add_woods(land: _Land) -> None:
    """Grow trees that stand closer together near the middle of the woods."""
    middle = Position(land.dice.roll(1, land.width - 2), land.dice.roll(3, land.height - 4), 0)
    size = land.dice.roll(3, 5)
    for x, y in land.tiles():
        distance = isqrt(distance_squared(middle, Position(x, y, 0)))
        if distance <= size and land.free((x, y)) and land.chance(48 - 8 * distance):
            land.put((x, y), land.pick(land.theme.trees))


def _scatter(land: _Land) -> None:
    """Put something to hide behind wherever there is nothing nearby."""
    spacing = land.dice.roll(*land.theme.spacing)
    for x, y in land.shuffled(land.tiles()):
        if not land.free((x, y)):
            continue
        rows = land.marks[max(0, 2 * (y - spacing)) : 2 * (y + spacing) + 3]
        left, right = max(0, 2 * (x - spacing)), 2 * (x + spacing) + 3
        # Where the ground changes height, somebody can get below it.
        heights = {
            letter
            for row in land.relief[max(0, y - spacing) : y + spacing + 1]
            for letter in row[max(0, x - spacing) : x + spacing + 1]
        }
        if len(heights) == 1 and not any(
            mark in WALLS or mark in BLOCKS for row in rows for mark in row[left:right]
        ):
            land.put(
                (x, y),
                land.pick(land.theme.crops if land.ground[y][x] == CROPS else land.theme.clutter),
            )


def _park(land: _Land) -> None:
    """Leave cars and other things on the streets, never two side by side."""
    # A floor can be made of the same thing as the street.
    indoors = {tile for site in land.sites for tile in _covered(site)}
    for x, y in land.shuffled(land.tiles()) if land.theme.parked else ():
        level = land.relief[y][x] == LEVEL
        paved = level and land.ground[y][x] == land.theme.road and (x, y) not in indoors
        on_street = land.streets and paved
        if on_street and land.mark((x, y)) == " " and land.chance(PARKED):
            around = [tile for tile in _Box(x, y, x, y).tiles(around=1) if land.inside(tile)]
            if not any(land.mark(tile) in BLOCKS for tile in around):
                land.put((x, y), land.pick(land.theme.parked))


def _place_squads(land: _Land) -> None:
    """Give both squads starting tiles, on opposite sides of the map."""
    for mark, count, spread, edge in ((SOLDIER, SOLDIERS, 2, -1), (ALIEN, ALIENS, 3, 1)):
        room = land.width - 2 - spread * (count - 1)
        left = 1 + land.dice.roll(0, max(0, room - 1))
        for number in range(count):
            depth = land.dice.roll(1, 2)
            y = depth if edge > 0 else land.height - 1 - depth
            dry = [
                x
                for x in range(land.width)
                if land.ground[y][x] != WATER and land.mark((x, y)) == " "
            ]
            wanted = left + number * spread
            # Of two that are equally near, the left one counts.
            tile = (min(dry, key=lambda x: abs(x - wanted)), y)
            land.put(tile, mark)
            land.kept.add(tile)


def _fill_pockets(land: _Land) -> None:
    """Fill tiles nobody can reach, such as a gap in the middle of a thicket."""

    def solid(tile: Tile) -> bool:
        return land.ground[tile[1]][tile[0]] == WATER or land.mark(tile) in BLOCKS

    start = next(tile for tile in land.tiles() if land.mark(tile) == SOLDIER)
    reached, queue = {start}, [start]
    while queue:
        x, y = queue.pop()
        for dx, dy in DIRECTIONS:
            beside = (x + dx, y + dy)
            wall = WALLS.get(land.marks[2 * y + 1 + dy][2 * x + 1 + dx])
            blocked = wall is not None and not wall.crossable
            if land.inside(beside) and beside not in reached and not blocked and not solid(beside):
                reached.add(beside)
                queue.append(beside)
    for tile in land.tiles():
        if tile not in reached and land.free(tile):
            land.put(tile, land.pick(land.theme.clutter))


def problem_with(terrain: Terrain) -> str | None:
    """Say why a map would play badly, or return None when it is fine."""
    battle_map = BattleMap(terrain.map)
    soldiers, aliens = terrain.soldiers, terrain.aliens
    if len(soldiers) != SOLDIERS or len(aliens) != ALIENS:
        return "somebody has no place to start"
    if min(distance_squared(a, b) for a in soldiers for b in aliens) < SAFE_DISTANCE**2:
        return "the squads start too close together"
    start, end = soldiers[len(soldiers) // 2], aliens[len(aliens) // 2]
    reach = battle_map.paths.reach(start)
    if any(tile not in reach for tile in battle_map.floors if battle_map.standable(tile)):
        return "part of the map cannot be reached"
    straight = 2 * isqrt(distance_squared(start, end))
    if reach[end][0] > straight * LONGEST_DETOUR:
        return "the way to the enemy is too long"
    step: Position | None = end
    while step is not None:
        if not any(
            any(battle_map.cover_around(t)) for t in battle_map.paths.reach(step, NEAR_COVER)
        ):
            return "there is no cover along the way"
        step = reach[step][1]
    return None


def _lay_out(dice: Dice, theme: Theme) -> Terrain:
    way = dice.roll(0, WAYS - 1)
    long, short = dice.roll(24, 27), dice.roll(20, 22)
    # A finished map is always wider than it is tall, because screens are.
    land = _Land(dice, theme, *((short, long) if way >= SIDEWAYS else (long, short)))
    _add_main_place(land)
    if theme.streets:
        _add_streets(land)
    _place_squads(land)
    _add_buildings(land)
    where = ""
    if land.chance(theme.water):
        # Nobody rolls for the kind of water when there is only one.
        only_one = bool(theme.by_stream) != bool(theme.by_creek)
        if theme.by_stream if only_one else land.chance(50):
            where = theme.by_stream if _add_stream(land) else where
        else:
            where = theme.by_creek if _add_creek(land) else where
    _add_roads(land)
    _dig_ditches(land)
    for _ in range(dice.roll(*theme.fields)):
        _add_field(land)
    woods = dice.roll(*theme.woods)
    for _ in range(woods):
        _add_woods(land)
    if woods > 1 and not where:
        where = theme.in_woods
    _park(land)
    _scatter(land)
    _fill_pockets(land)

    ground = turn(["".join(row) for row in land.ground], way)
    marks = turn(["".join(row) for row in land.marks], way)
    relief = turn_relief(["".join(row) for row in land.relief], way)
    name = f"{land.sites[0].place.name} {where or theme.where}"
    return Terrain(
        to_map(name, ground, marks, tuple(_buildings(land, way)), relief),
        tuple(places(marks, SOLDIER)),
        tuple(places(marks, ALIEN)),
    )


def generate(seed: int) -> Terrain:
    """Return the map for a seed. The same seed always gives the same map."""
    dice = Dice(seed, "map")
    theme = THEMES[dice.roll(0, len(THEMES) - 1)]
    problem = None
    for _ in range(MOST_LAYOUTS):
        terrain = _lay_out(dice, theme)
        problem = problem_with(terrain)
        if problem is None:
            return terrain
    raise RuntimeError(f"Seed {seed} has no map that can be played: {problem}.")
