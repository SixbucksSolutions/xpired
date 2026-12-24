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

# In tiles. Nobody should see an enemy before the first move, and aliens see 11 tiles.
SAFE_DISTANCE = 13
# The way to the enemy may cost this many times as much as a straight walk.
LONGEST_DETOUR = 2
# How far a unit on its way to the enemy may be from cover, in movement points. A step on level
# ground costs 2.
NEAR_COVER = 6

# On a map without streets, places at most this many tiles apart count as close.
NEIGHBORS = 4
# How many places to try before giving up, because big ones often have no room left.
TRIES = 5
# How many maps choose the first building after the main place only from those with several floors,
# in percent. Others get one by chance.
TALL = 35
# About 2 layouts in 100 are thrown away, and 8 in 100 in the worst theme, the spruce forest. So
# this many in a row means that a drawing is broken.
MOST_LAYOUTS = 50
# How likely it is that something wants to park on an empty tile of a street, in percent.
PARKED = 14
# What each tile under a street costs water, on top of the 1 to 9 that every tile costs. So water
# goes under a street to get across, and seldom along it.
UNDER_STREET = 20
# How many footbridges cross a canal that takes the place of a street, where there is room.
BRIDGES = 3

type Tile = tuple[int, int]


class Terrain(NamedTuple):
    """A map, and the tiles where each squad starts. They are listed row by row."""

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
        """Return how many tiles are between two boxes. It is below 0 when they overlap.

        A box from x 2 to x 4 and one from x 7 to x 9 in the same rows have a gap of 2: the tiles 5
        and 6. Boxes that are apart both ways count the larger of the two gaps.
        """
        across = max(self.left - other.right, other.left - self.right)
        down = max(self.top - other.bottom, other.top - self.bottom)
        return max(across, down) - 1

    def tiles(self, around: int = 0) -> Iterable[Tile]:
        """Return the tiles inside and up to a distance around it, row by row."""
        for y in range(self.top - around, self.bottom + around + 1):
            for x in range(self.left - around, self.right + around + 1):
                yield x, y


class _Site(NamedTuple):
    """A place that is turned the way it will stand, and where on the map that is."""

    place: Place
    rows: list[str]
    ground: list[str]
    roof: list[str]
    relief: list[str]
    upper: list[Storey]
    box: _Box


class _Land:
    """The map while it is being made. Every step below writes into the same drawings.

    - `ground` and `relief` have one letter for each tile: what it is made of, and how high it is.
    - `marks` has what stands on tiles and between them. It has 2W + 1 columns and 2H + 1 rows, as
      `drawing.py` explains. So tile (x, y) is in column 2x + 1 of row 2y + 1, and the edge to its
      right is one column further.
    - `kept` are tiles that must stay open, such as those around a building and on a road.
    - `sites` are the places built so far. The first one is the main place.
    - `streets` are the straight streets, with the pavement on both sides.
    """

    def __init__(self, dice: Dice, theme: Theme, width: int, height: int) -> None:
        self.dice = dice
        self.theme = theme
        self.width = width
        self.height = height
        self.ground = [[theme.ground] * width for _ in range(height)]
        self.relief = [[LEVEL] * width for _ in range(height)]
        self.marks = [[" "] * (2 * width + 1) for _ in range(2 * height + 1)]
        self.kept: set[Tile] = set()
        self.sites: list[_Site] = []
        self.streets: list[_Box] = []

    def tiles(self) -> Iterable[Tile]:
        return ((x, y) for y in range(self.height) for x in range(self.width))

    def inside(self, tile: Tile) -> bool:
        return 0 <= tile[0] < self.width and 0 <= tile[1] < self.height

    def mark(self, tile: Tile) -> str:
        return self.marks[2 * tile[1] + 1][2 * tile[0] + 1]

    def free(self, tile: Tile) -> bool:
        """Say whether something can still grow or be put on this tile."""
        x, y = tile
        return (
            self.inside(tile)
            and tile not in self.kept
            and self.ground[y][x] in (self.theme.ground, CROPS)
            and self.mark(tile) == " "
        )

    def on_street(self, tile: Tile) -> bool:
        """Say whether a tile is part of a street. Its pavement counts too."""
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
        """Put the items in a random order.

        This is the Fisher-Yates shuffle. It swaps the last item with a random one, which may be
        itself, then the one before it with a random one of those that are left, and so on. Every
        order is equally likely. `random.shuffle` would not do, because all chance has to come from
        our own dice, and the sim engine in Rust has to get the same order.
        https://en.wikipedia.org/wiki/Fisher%E2%80%93Yates_shuffle
        """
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
        """Find the cheapest way from any start to any end, and list its tiles from the end back.

        This is Dijkstra's algorithm. Think of water that spreads from the starts and reaches cheap
        tiles first. `queue` is a heap with every tile that the water touches next, each with what
        the whole way there costs. The cheapest one comes out, is settled for good, and puts its
        neighbors in. The first end that comes out has the cheapest way of all, because everything
        still in the heap costs at least as much. `came_from` has the tile before each settled one,
        so following it from the end gives the way.
        https://en.wikipedia.org/wiki/Dijkstra%27s_algorithm

        **Why ways wind.** On open land where all tiles cost the same, the cheapest way is as short
        as it can be. So a `winding` way first rolls a price from 1 to 9 for every tile of the map,
        row by row, and it pays to go around a tile for 9 when that takes three tiles for 1. A way
        that does not wind pays 5 for each tile, the average of those rolls. `cost` adds to the
        price of a tile, or rules the tile out by returning None. Starts are free.

        The prices are rolled even if there is no start, or no way at all. Then the list is empty.

        Of ways that cost the same, the one wins whose last tile comes first by X and then Y. The
        same goes for the tile before each tile. Tuples in the heap do that by themselves: Python
        compares the totals first, then the tiles, then the tiles before them.
        """
        rough = {tile: self.dice.roll(1, 9) if winding else 5 for tile in self.tiles()}
        queue: list[tuple[int, Tile, Tile | None]] = [
            (0, tile, None) for tile in starts if cost(tile) is not None
        ]
        heapq.heapify(queue)
        came_from: dict[Tile, Tile | None] = {}
        while queue:
            total, tile, before = heapq.heappop(queue)
            # A tile can be in the heap several times, once for each neighbor that leads to it. The
            # first one that comes out was the cheapest, and the others are left over.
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
    """Turn a place in a random way, and list where it fits then, row by row.

    There are always at least two tiles between two places. The way is rolled even if it then fits
    nowhere.
    """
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
    """Copy a place onto the land, and keep everything on it and right around it open."""
    land.sites.append(site)
    land.kept.update(site.box.tiles(around=1))
    for (x, y), letter in zip(site.box.tiles(), "".join(site.ground), strict=True):
        if letter != SAME:
            land.ground[y][x] = letter
    for (x, y), letter in zip(site.box.tiles(), "".join(site.relief), strict=True):
        land.relief[y][x] = letter
    for row, line in enumerate(site.rows):
        for column, mark in enumerate(line):
            # The row and the column are both even at a corner. What a corner says about heights and
            # the open sky is in `ground`, `relief` and `roof` already. It must not end up here,
            # because `_scatter` would take the 8 of a hill for a shrine.
            joint = mark == JOINT and row % 2 != column % 2
            solid = mark in WALLS or mark in BLOCKS or mark == LADDER
            if joint or (solid and (row % 2 or column % 2)):
                land.marks[2 * site.box.top + row][2 * site.box.left + column] = mark


def _add_main_place(land: _Land) -> None:
    """Build the place that names the map, on one of the third of all spots nearest the middle.

    Spots that are equally near stay in the order row by row. It rolls for the place, which way it
    faces, and the spot.
    """
    middle = Position(land.width // 2, land.height // 2, 0)

    def off_center(site: _Site) -> int:
        left, top, right, bottom = site.box
        return distance_squared(Position((left + right) // 2, (top + bottom) // 2, 0), middle)

    spots = sorted(_spots(land, land.pick(land.theme.main)), key=off_center)
    _build(land, land.pick(spots[: max(1, len(spots) // 3)]))


def _add_streets(land: _Land) -> None:
    """Lay a straight street right beside the main place, and sometimes another one across it.

    A street is a strip 4 tiles wide from one edge of the map to the other: pavement, two tiles of
    road, pavement. One that runs across can be above or below the main place, and one that runs
    down can be to its left or right. If both kinds have room, a roll says whether the map gets
    only one of them, and then another one says which. The last rolls choose the side for each.
    """
    left, top, right, bottom = land.sites[0].box
    across = [
        _Box(0, first, land.width - 1, first + 3)
        for first in (top - 4, bottom + 1)
        # At least two rows stay free of it at the top and at the bottom.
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
    # The road without the pavement. All of the pavement was laid before, so where two streets
    # cross, both roads go through.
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
    # A street made of water is a canal.
    if land.theme.road == WATER:
        for lane in lanes:
            _add_bridges(land, lane, [other for other in lanes if other != lane])


def _add_bridges(land: _Land, canal: _Box, others: list[_Box]) -> None:
    """Lay footbridges with a low wall on both sides over a canal, away from other canals.

    The canal is cut into `BRIDGES` equal parts, and each part gets one bridge if there is room. A
    bridge is one tile wide and never at the end of its part, so two of them are never side by
    side. Nothing is rolled for a part without room.
    """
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
    """Add more places around the main one, until there are enough or nothing fits.

    It rolls whether the first one should have several floors, and how many places to add. Then,
    for each: the order in which to try places, which way each one faces that it tries, whether it
    should stand close to something, and the spot.
    """
    tall = land.chance(TALL)
    for number in range(land.dice.roll(*land.theme.more_places)):
        used = [site.place for site in land.sites]
        unused = [place for place in land.theme.others if place not in used]
        # It comes first, while there is still room for it. If the theme has none left, any will do.
        if tall and number == 0:
            unused = [place for place in unused if place.upper] or unused
        # This is a generator, so it stops turning places, and rolling for that, at the first one
        # that fits.
        tries = (_spots(land, place) for place in land.shuffled(unused)[:TRIES])
        spots = next((found for found in tries if found), None)
        # The map gets no more places then, even if only tall ones were tried.
        if spots is None:
            return
        # Most buildings stand along a street or close to another one, like the parts of a farm: 65%
        # of them, and more by chance. On a map with streets, close means at most 1 tile away from
        # one.
        beside = land.streets or [site.box for site in land.sites]
        near = 1 if land.streets else NEIGHBORS
        if land.chance(65):
            spots = [spot for spot in spots if min(map(spot.box.gap, beside)) <= near] or spots
        _build(land, land.pick(spots))


def _winding_way(land: _Land) -> list[Tile]:
    """Find a way for water from the left side of the map to the right, around the buildings.

    It may go under a street. The street then stays as it is, like a bridge. It rolls for the row
    where the water starts, and then for the price of every tile.
    """
    # One row less at the bottom, because a stream also takes the row below its way.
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
    """Lower the bed of a creek, except where a road or a path crosses it.

    Paving changed the ground there, so those tiles are no creek any more. The road stays level, as
    if the water ran through a pipe below it.
    """
    for x, y in land.tiles():
        if land.ground[y][x] == CREEK:
            land.relief[y][x] = DITCH


def _add_stream(land: _Land) -> bool:
    """Run a stream that nobody can wade through, with fords to cross it.

    Say whether there was room for it. A stream is two tiles wide: each tile of the way and the one
    below it. For the fords, the map is cut into two or three parts from left to right, and in each
    of them two columns next to each other become shallow. The tiles above and below a ford stay
    open.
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
    """Return the tiles of a place that are under a roof or a floor, and the letter of that."""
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

    The `scale` is 1 for a drawing with one letter for each tile. It is 2 for one with edges, which
    has two letters for each tile and one more row and column at the end.
    """
    edge = scale - 1
    left, top = scale * site.box.left, scale * site.box.top
    width = scale * land.width + edge
    blank = NOTHING * width
    middle = [(NOTHING * left + row).ljust(width) for row in drawing]
    below = scale * land.height + edge - top - len(drawing)
    return [*[blank] * top, *middle, *[blank] * below]


def _doorsteps(land: _Land, site: _Site) -> list[Tile]:
    """List the tiles right outside the doors of a building. A gap in a wall counts too."""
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
    """Make sure a road crosses the map, and lead a path to it from every house.

    Without streets, it rolls whether the road runs from left to right or from top to bottom, where
    it starts, where it ends, and the price of every tile. Streets are roads already, so nothing is
    rolled for them. Then comes the path for each place, in the order in which they were built.
    Without streets it winds, and that rolls prices even for a place without a roof, which gets no
    path.
    """
    built = {tile for site in land.sites for tile in site.box.tiles()}

    def cost(tile: Tile) -> int | None:
        x, y = tile
        if tile in built:
            return None
        # What it costs on top of the price of the tile. So a road looks for a ford, and builds a
        # bridge over deep water only if every other way is much longer. The bridge needs no code of
        # its own: paving puts a road or a path where the water was.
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
        # Look again for each place. Where paths are made of the same thing as the road, a path may
        # end at the path of an earlier place.
        road = {(x, y) for x, y in land.tiles() if land.ground[y][x] == land.theme.road}
        pave(_doorsteps(land, site), road, land.theme.path)


def _add_field(land: _Land) -> None:
    """Plant a field, with something such as a hedge or a stone wall around most of it.

    It rolls for the width, the height, the left column and the top row. If less than 70% of the
    tiles there are free, there is no field. Otherwise it rolls for what stands around it, and then
    for every open side whether it stands there too.
    """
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
    # Every open side rolls the dice, so the order counts: by X, then Y, then north, east, south and
    # west.
    for x, y in sorted(planted):
        for dx, dy in DIRECTIONS:
            beside = (x + dx, y + dy)
            if beside not in field and land.free(beside) and land.chance(80):
                land.marks[2 * y + 1 + dy][2 * x + 1 + dx] = border


def _add_woods(land: _Land) -> None:
    """Grow trees that stand closer together near the middle of the woods.

    It rolls for the column and the row of the middle, and for the size. Then every free tile in
    reach rolls for a tree, row by row, and rolls again for its kind if it gets one. The chance is
    48% in the middle and 8 less for every tile away from it, so it is 8% at a distance of 5.
    """
    middle = Position(land.dice.roll(1, land.width - 2), land.dice.roll(3, land.height - 4), 0)
    size = land.dice.roll(3, 5)
    for x, y in land.tiles():
        distance = isqrt(distance_squared(middle, Position(x, y, 0)))
        if distance <= size and land.free((x, y)) and land.chance(48 - 8 * distance):
            land.put((x, y), land.pick(land.theme.trees))


def _scatter(land: _Land) -> None:
    """Put something to hide behind wherever there is nothing nearby.

    It rolls how far things stand apart on this map, and then goes over all tiles in a random
    order. What it puts down counts for the tiles that come later. Row by row, things would line up
    in a grid.
    """
    spacing = land.dice.roll(*land.theme.spacing)
    for x, y in land.shuffled(land.tiles()):
        if not land.free((x, y)):
            continue
        # Everything on the tiles up to `spacing` away and on the edges around them. In the columns
        # and rows of `marks`, that is from 2 * (x - spacing) to 2 * (x + spacing) + 2. A slice
        # leaves out its end, hence the 3.
        rows = land.marks[max(0, 2 * (y - spacing)) : 2 * (y + spacing) + 3]
        left, right = max(0, 2 * (x - spacing)), 2 * (x + spacing) + 3
        # Where the ground changes height, somebody can take cover below the higher part.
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
    """Leave cars and other things on the streets, never beside something else, not even diagonally.

    It goes over all tiles in a random order. Every empty tile of a street rolls whether something
    wants to park there. Only if it does and has room does it roll for what that is. A theme with
    something to park and without streets rolls for the order all the same, and nothing is parked.
    """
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
    """Give both squads starting tiles, the soldiers at the bottom and the aliens at the top.

    For each squad, it rolls how far from the left it starts. Then it rolls for each unit whether
    that is one or two rows away from the edge of the map. A unit should be `spread` tiles to the
    right of the one before it. If there is water, or somebody has that tile, it takes the nearest
    free one of the row.
    """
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
            # Of two that are equally near, the left one counts.
            wanted = left + number * spread
            tile = (min(dry, key=lambda x: abs(x - wanted)), y)
            land.put(tile, mark)
            land.kept.add(tile)


def _fill_pockets(land: _Land) -> None:
    """Fill tiles nobody can reach, such as a gap in the middle of a thicket.

    A flood fill finds them: start with the tile of a soldier, go on to every open tile beside a
    tile that was reached, and repeat that until nothing new turns up. What it never reached is a
    pocket, and gets something put on it, row by row. https://en.wikipedia.org/wiki/Flood_fill

    It takes no diagonal steps and does not have to. A diagonal step is only allowed where two
    straight ones around the corner are too. It does not look at heights either. `problem_with`
    later asks the real rules of movement whether everything can be reached.
    """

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
    """Say why a map cannot be used, or return None when it can. See "Maps" in `docs/rules.md`.

    `reach` has, for every tile that somebody can get to, what the way there costs and the tile
    before it. So the last loop walks back from the aliens to the soldiers, one tile at a time.
    """
    battle_map = BattleMap(terrain.map)
    soldiers, aliens = terrain.soldiers, terrain.aliens
    if len(soldiers) != SOLDIERS or len(aliens) != ALIENS:
        return "somebody has no place to start"
    if min(distance_squared(a, b) for a in soldiers for b in aliens) < SAFE_DISTANCE**2:
        return "the squads start too close together"
    # One unit stands for each squad: the third soldier and the third alien, row by row. On a map
    # that was turned on its side, that is the one in the middle. On the others, it can be any.
    start, end = soldiers[len(soldiers) // 2], aliens[len(aliens) // 2]
    reach = battle_map.paths.reach(start)
    if any(tile not in reach for tile in battle_map.floors if battle_map.standable(tile)):
        return "part of the map cannot be reached"
    # A step on open ground costs 2.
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
    """Make one map. The order of the steps here is the order of the rolls.

    - Streets come after the main place, because they run right beside it.
    - Squads come early, so that nothing is built or grown on their tiles. They come after the
      streets, which can be canals.
    - Roads come after the water, because they cross it.
    - Ditches come after the roads, so that a road stays level where it crosses a creek.
    - Small things come last and fill what is left.
    """
    # How the finished map will be turned. From `SIDEWAYS` on, turning swaps its width and height,
    # so the land is laid out tall. A finished map is always wider than it is tall, because screens
    # are.
    way = dice.roll(0, WAYS - 1)
    long, short = dice.roll(24, 27), dice.roll(20, 22)
    land = _Land(dice, theme, *((short, long) if way >= SIDEWAYS else (long, short)))
    _add_main_place(land)
    if theme.streets:
        _add_streets(land)
    _place_squads(land)
    _add_buildings(land)
    where = ""
    if land.chance(theme.water):
        # Nobody rolls for the kind of water when the theme has a name for only one.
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
    """Return the map for a seed.

    The first roll chooses the theme. If a layout cannot be used, the next one goes on with the
    same dice, so it comes out differently and still depends on nothing but the seed.
    """
    dice = Dice(seed, "map")
    theme = THEMES[dice.roll(0, len(THEMES) - 1)]
    problem = None
    for _ in range(MOST_LAYOUTS):
        terrain = _lay_out(dice, theme)
        problem = problem_with(terrain)
        if problem is None:
            return terrain
    raise RuntimeError(f"Seed {seed} has no map that can be played: {problem}.")
