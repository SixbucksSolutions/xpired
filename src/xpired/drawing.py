"""Maps as text drawings, which are easy to write by hand, turn around and print.

`xpired/places/place.py` says how to draw a place of your own. The letters are listed here:
`TERRAIN` has those of the ground, `WALLS` what can be on an edge and `BLOCKS` what can stand on a
tile. The same letter can mean something else in each of them.

A drawing of W by H tiles has 2W + 1 columns and 2H + 1 rows. Counted from 0, tiles are at odd
columns and odd rows, and the edges between them are at the places in between, so this is a room
of two tiles with a window on its left, a hay bale and a doorway on its right:

    +-+-+
    wh
    +-+-+

A dot on the edge between two tiles with the same letter says that one thing stands on both.
So `V.V V` is a long van beside a short one.

A relief is a drawing with one letter for each tile, which says how high the ground is there. A
`+` is level with most of the map, a digit is that much higher and a `-` is a ditch 4 deep. An arrow
is a slope and points up. It rises evenly from the tile behind it to the one ahead, and so do
several arrows in a row. Each tile has to rise by the same even number. This is a hill 8 high with a
slope on its left and a cliff on its right:

    +>>88+

Stairs are arrows too. The ground, or the floor, is made of `STAIRS` there. Two of them in a row
climb a storey, from the tile behind them to the floor above the tile ahead, and there is a `HOLE`
in the floor above them.
"""

from collections.abc import Iterable, Iterator, Sequence
from dataclasses import replace
from typing import NamedTuple

from xpired.map_data import (
    ANYTHING,
    DIRECTIONS,
    EXPLOSIONS,
    HIGH,
    HIGH_COVER,
    LOW,
    LOW_COVER,
    NORTH_EDGE,
    POOR_COVER,
    STOREY,
    UNBREAKABLE,
    WEST_EDGE,
    Edge,
    Link,
    MapData,
    ObstacleData,
    Position,
    Structure,
    TerrainType,
    Tile,
    edge_beside,
)

GRASS = "."
INDOORS = "_"
TRACK = "="
CROPS = ","
WATER = "~"
FORD = ":"
CREEK = ";"
STREET = "+"
PAVEMENT = "#"
COBBLES = "o"
DECK = "|"
DIRT = "-"
SAND = "'"
SNOW = "*"
MUD = "m"
DEEP_SNOW = "%"
ROOF = "^"
STEEP_ROOF = "A"
STAIRS = "/"
# Where there is no tile at all.
NOTHING = " "
# In a drawing of what is above a floor, a hole, such as the one above some stairs. What is below it
# still counts as indoors.
HOLE = "O"

# What each letter means to the rules: whether anybody can stand there, and what it adds to
# the cost of a step.
TERRAIN = {
    kind.letter: kind
    for kind in (
        TerrainType(letter=GRASS, name="grass", passable=True, cost=0),
        TerrainType(letter=INDOORS, name="floor", passable=True, cost=0),
        TerrainType(letter=TRACK, name="track", passable=True, cost=0),
        TerrainType(letter=CROPS, name="crops", passable=True, cost=0),
        TerrainType(letter=WATER, name="water", passable=False, cost=0),
        TerrainType(letter=FORD, name="ford", passable=True, cost=0),
        TerrainType(letter=CREEK, name="creek", passable=True, cost=0),
        TerrainType(letter=STREET, name="street", passable=True, cost=0),
        TerrainType(letter=PAVEMENT, name="pavement", passable=True, cost=0),
        TerrainType(letter=COBBLES, name="cobbles", passable=True, cost=0),
        TerrainType(letter=DECK, name="deck", passable=True, cost=0),
        TerrainType(letter=DIRT, name="dirt", passable=True, cost=0),
        TerrainType(letter=SAND, name="sand", passable=True, cost=0),
        TerrainType(letter=SNOW, name="snow", passable=True, cost=0),
        TerrainType(letter=MUD, name="mud", passable=True, cost=1),
        TerrainType(letter=DEEP_SNOW, name="deep snow", passable=True, cost=1),
        TerrainType(letter=ROOF, name="roof", passable=True, cost=0),
        TerrainType(letter=STEEP_ROOF, name="steep roof", passable=False, cost=0),
        TerrainType(letter=STAIRS, name="stairs", passable=True, cost=0),
    )
}

# The letters of a relief.
LEVEL = "+"
DITCH = "-"
HEIGHTS = {LEVEL: 0, DITCH: -LOW} | {str(height): height for height in range(1, 10)}
# Slopes, by which way is up, in the order of `DIRECTIONS`.
ARROWS = "^>v<"

# What it costs to climb a ladder up or down, for each storey.
LADDER_COST = 4
# The same as a step on level ground.
STAIRS_COST = 2

LADDER = "L"
SOLDIER = "S"
ALIEN = "A"
# On the edge between two tiles, this means that the thing on one continues on the other.
JOINT = "."

# How many ways a drawing can face: four turns, each with a mirrored version.
WAYS = 8
# From this way on, a drawing lies on its side.
SIDEWAYS = 4


# The height of something tall that everybody sees and shoots through.
SEE_THROUGH = 0


class Kind(NamedTuple):
    name: str
    height: int
    hp: int
    toughness: int = ANYTHING
    glass: bool = False
    # Only doors have this. See `ObstacleData`.
    starts_open: bool | None = None

    @property
    def crossable(self) -> bool:
        return self.starts_open is not None or SEE_THROUGH < self.height < HIGH

    @property
    def cover(self) -> int:
        if self.height == SEE_THROUGH:
            return 0 if self.glass else POOR_COVER
        return HIGH_COVER if self.height >= HIGH else LOW_COVER


WALLS = {
    "-": Kind("wall", HIGH, 6, EXPLOSIONS),
    "|": Kind("wall", HIGH, 6, EXPLOSIONS),
    # The wall under the glass is as tough as the wall around it.
    "w": Kind("window", LOW, 6, EXPLOSIONS, glass=True),
    # Glass from the floor to the ceiling.
    "g": Kind("glass wall", SEE_THROUGH, 1, glass=True),
    "s": Kind("stone wall", LOW, 6, EXPLOSIONS),
    "e": Kind("hedge", LOW, 4),
    "f": Kind("fence", LOW, 2),
    "i": Kind("railing", LOW, 4),
    # A low ridge of earth, sand or snow that somebody piled up.
    "m": Kind("berm", LOW, 0, UNBREAKABLE),
    "y": Kind("wooden wall", HIGH, 3, EXPLOSIONS),
    "/": Kind("paper wall", HIGH, 1),
    "{": Kind("canvas", HIGH, 1),
    "#": Kind("mud wall", HIGH, 8, EXPLOSIONS),
    ":": Kind("trellis", LOW, 1),
    "*": Kind("wire fence", SEE_THROUGH, 2),
    "]": Kind("iron bars", SEE_THROUGH, 4, EXPLOSIONS),
    # Doors. A doorway without one is a gap.
    "(": Kind("wooden door", HIGH, 4, starts_open=False),
    ")": Kind("wooden door", HIGH, 4, starts_open=True),
    "}": Kind("steel door", HIGH, 6, EXPLOSIONS, starts_open=False),
    # It has glass in the top half, so people see over the rest of it.
    "<": Kind("half-glass door", LOW, 4, glass=True, starts_open=False),
}
DOORS = {letter for letter, kind in WALLS.items() if kind.starts_open is not None}
BLOCKS = {
    "a": Kind("altar", LOW, 8, EXPLOSIONS),
    "b": Kind("bush", LOW, 2),
    "B": Kind("barrel", LOW, 3),
    "c": Kind("crate", HIGH, 4),
    "C": Kind("container", HIGH, 16),
    "d": Kind("table", LOW, 3),
    "D": Kind("flower bed", LOW, 2),
    "E": Kind("wood pile", LOW, 5),
    "F": Kind("fountain", LOW, 12, EXPLOSIONS),
    "g": Kind("gravestone", LOW, 4, EXPLOSIONS),
    "G": Kind("generator", LOW, 8),
    "h": Kind("hay bale", LOW, 3),
    "H": Kind("beehive", LOW, 2),
    "I": Kind("pillar", HIGH, 12, EXPLOSIONS),
    "j": Kind("bench", LOW, 3),
    "J": Kind("palm tree", HIGH, 6),
    "k": Kind("boulder", LOW, 0, UNBREAKABLE),
    "K": Kind("bicycle rack", LOW, 3),
    "l": Kind("log", LOW, 4),
    "M": Kind("statue", HIGH, 12, EXPLOSIONS),
    "n": Kind("counter", LOW, 5),
    "N": Kind("boat", LOW, 5),
    "o": Kind("water tank", LOW, 8),
    "O": Kind("silo", HIGH, 14),
    "p": Kind("pew", LOW, 3),
    "P": Kind("pallets", LOW, 4),
    "q": Kind("machine", HIGH, 10),
    "Q": Kind("sofa", LOW, 3),
    "r": Kind("rubble", LOW, 8),
    "R": Kind("cart", LOW, 4),
    "t": Kind("tree", HIGH, 6),
    "T": Kind("tractor", HIGH, 12),
    "u": Kind("bed", LOW, 3),
    "v": Kind("car", LOW, 6),
    "V": Kind("van", HIGH, 8),
    "W": Kind("well", LOW, 12, EXPLOSIONS),
    "x": Kind("shelves", HIGH, 4),
    "X": Kind("wreck", HIGH, 10),
    "Y": Kind("climbing frame", LOW, 4),
    "z": Kind("dumpster", LOW, 8),
    "Z": Kind("planter", LOW, 6),
    "!": Kind("standing stone", HIGH, 0, UNBREAKABLE),
    "$": Kind("fuel pump", LOW, 5),
    "%": Kind("pipes", LOW, 8),
    "&": Kind("campfire", LOW, 2),
    ">": Kind("conveyor", LOW, 5),
    "?": Kind("stove", LOW, 6),
    "@": Kind("boiler", HIGH, 10),
    "^": Kind("snowdrift", LOW, 5),
    "0": Kind("jar", LOW, 3),
    "1": Kind("stone lantern", LOW, 6, EXPLOSIONS),
    "2": Kind("snowmobile", LOW, 5),
    "3": Kind("market stall", LOW, 3),
    "4": Kind("radio mast", HIGH, 5),
    "5": Kind("termite mound", HIGH, 10),
    "6": Kind("cactus", HIGH, 3),
    "7": Kind("bamboo", HIGH, 3),
    "8": Kind("shrine", HIGH, 8),
    "9": Kind("scooter", LOW, 2),
    "=": Kind("bus", HIGH, 12),
    "[": Kind("scaffolding", LOW, 4),
}
PARAPET = Kind("parapet", LOW, 6, EXPLOSIONS)

# A building with fewer supports, such as a tea house with paper walls, never collapses.
FEWEST_SUPPORTS = 4


class Storey(NamedTuple):
    """One floor of a building above the ground floor, in drawings.

    They are as large as the place it belongs to, or as the whole map in a `Building`.

    `marks` is what stands on it, `relief` has the arrows of its stairs and `roof` is what is
    above it.
    """

    marks: Sequence[str]
    relief: Sequence[str]
    roof: Sequence[str]


class Building(NamedTuple):
    """The name of a building and a drawing of what is above its ground floor.

    That is a roof, or the first of the `upper` floors. The drawing is as large as the whole map.
    """

    name: str
    roof: Sequence[str]
    upper: Sequence[Storey] = ()


def turn(rows: Sequence[str], way: int) -> list[str]:
    """Turn or mirror a drawing. Way 0 leaves it as it is."""
    turned = ["".join(column) for column in zip(*rows, strict=True)] if way & 4 else list(rows)
    if way & 1:
        turned = [row[::-1] for row in turned]
    return turned[::-1] if way & 2 else turned


def turn_relief(rows: Sequence[str], way: int) -> list[str]:
    """Turn or mirror a relief like `turn` does, with its arrows."""
    arrows = str.maketrans({arrow: _turned_arrow(arrow, way) for arrow in ARROWS})
    return [row.translate(arrows) for row in turn(rows, way)]


def turn_storey(storey: Storey, way: int) -> Storey:
    marks, relief, roof = storey
    return Storey(turn(marks, way), turn_relief(relief, way), turn(roof, way))


def _turned_arrow(arrow: str, way: int) -> str:
    dx, dy = DIRECTIONS[ARROWS.index(arrow)]
    if way & 4:
        dx, dy = dy, dx
    return ARROWS[DIRECTIONS.index((-dx if way & 1 else dx, -dy if way & 2 else dy))]


def places(marks: Sequence[str], mark: str) -> list[Position]:
    """Return every tile with this mark on it, in reading order, as if all were on level 0."""
    return [
        Position(column, row, 0)
        for row, line in enumerate(marks[1::2])
        for column, found in enumerate(line[1::2])
        if found == mark
    ]


def to_map(
    name: str,
    ground: Sequence[str],
    marks: Sequence[str],
    buildings: Sequence[Building] = (),
    relief: Sequence[str] = (),
) -> MapData:
    """Turn a drawing of the ground, one of everything on it and the buildings into a map.

    The ground is level without a relief.
    """
    above = [tile for building in buildings for tile in _tiles_above(building)]
    tiles = [*_ground(ground, relief), *above]
    used = {tile.terrain for tile in tiles}
    flat = {tile.position for tile in above if tile.terrain == ROOF}
    upper = [
        (level, storey.marks)
        for building in buildings
        for level, storey in enumerate(building.upper, start=1)
    ]
    stairs = tuple(_stairs(tiles))
    drawn = [found for level, page in ((0, marks), *upper) for found in _obstacles(page, level)]
    walls = {place for _, place in drawn if isinstance(place, Edge)}
    parapets = _parapets(flat, {tile.position for tile in above}, walls, stairs)
    obstacles = tuple(
        _obstacle(number, found) for number, found in enumerate([*drawn, *parapets], start=1)
    )
    indoors = {at for building in buildings for at in _indoors(building)}
    obstacles = tuple(_with_swings(obstacles, indoors & {tile.position for tile in tiles}))
    ladders = (
        _ladder(foot._replace(level=level), flat)
        for level, page in ((0, marks), *upper)
        for foot in places(page, LADDER)
    )
    links = (*ladders, *stairs)
    return MapData(
        name=name,
        width=len(ground[0]),
        height=len(ground),
        terrain=tuple(kind for letter, kind in TERRAIN.items() if letter in used),
        # The same map always lists its tiles in the same order.
        tiles=tuple(sorted(tiles, key=lambda tile: (tile.level, tile.y, tile.x))),
        obstacles=obstacles,
        links=links,
        structures=tuple(_structures(buildings, ground, obstacles, links)),
    )


def _ground(ground: Sequence[str], relief: Sequence[str]) -> Iterator[Tile]:
    for y, row in enumerate(ground):
        for x, letter in enumerate(row):
            if letter == STAIRS:
                yield Tile(x, y, 0, letter, *_stair(ground, relief, x, y))
            elif letter != NOTHING:
                height, up, rise = _surface(relief, x, y) if relief else (0, 0, 0)
                yield Tile(x, y, 0, letter, height, up, rise)


def _surface(relief: Sequence[str], x: int, y: int) -> tuple[int, int, int]:
    """Return how high the low side of a tile is, which way it rises and by how much."""
    letter = relief[y][x]
    if letter not in ARROWS:
        return HEIGHTS[letter], 0, 0
    up = ARROWS.index(letter)
    dx, dy = DIRECTIONS[up]
    behind, low = _end_of_slope(relief, x, y, -dx, -dy)
    ahead, high = _end_of_slope(relief, x, y, dx, dy)
    rise, rest = divmod(high - low, behind + ahead - 1)
    if rise <= 0 or rise % 2 or rest:
        raise ValueError(f"The slope at {x}, {y} cannot rise evenly from {low} to {high}.")
    return low + rise * (behind - 1), up, rise


def _end_of_slope(relief: Sequence[str], x: int, y: int, dx: int, dy: int) -> tuple[int, int]:
    """Follow the same arrows one way. Return how far away they end, and the height there."""
    arrow = relief[y][x]
    steps = 1
    while True:
        column, row = x + dx * steps, y + dy * steps
        inside = 0 <= row < len(relief) and 0 <= column < len(relief[row])
        letter = relief[row][column] if inside else NOTHING
        if letter in HEIGHTS:
            return steps, HEIGHTS[letter]
        if letter != arrow:
            raise ValueError(f"The slope at {x}, {y} does not run between two level tiles.")
        steps += 1


def _stair(letters: Sequence[str], relief: Sequence[str], x: int, y: int) -> tuple[int, int, int]:
    """Return the same as `_surface` for one of two stairs in a row, counted from their floor."""
    arrow = relief[y][x]
    up = ARROWS.index(arrow)

    def goes_on(way: int) -> bool:
        column, row = x + way * DIRECTIONS[up][0], y + way * DIRECTIONS[up][1]
        inside = 0 <= row < len(letters) and 0 <= column < len(letters[row])
        return inside and (letters[row][column], relief[row][column]) == (STAIRS, arrow)

    if goes_on(1) == goes_on(-1):
        raise ValueError(f"The stairs at {x}, {y} are not two tiles long.")
    half = STOREY // 2
    return (0 if goes_on(1) else half), up, half


def _stairs(tiles: Sequence[Tile]) -> Iterator[Link]:
    """Lead every upper stair to the floor above."""
    at = {tile.position: tile for tile in tiles}
    for tile in tiles:
        if tile.terrain == STAIRS:
            x, y, level = tile.position
            dx, dy = DIRECTIONS[tile.up]
            if Position(x, y, level + 1) in at:
                raise ValueError(f"The stairs at {x}, {y} on level {level} have no hole above.")
            top = Position(x + dx, y + dy, level + 1)
            if tile.height % STOREY:
                if top not in at or at[top].rise or not TERRAIN[at[top].terrain].passable:
                    raise ValueError(f"The stairs at {x}, {y} on level {level} lead nowhere.")
                yield Link(a=tile.position, b=top, kind="stairs", cost=STAIRS_COST)


def _ladder(foot: Position, roof: set[Position]) -> Link:
    """Lean a ladder against the building beside its foot, up to the lowest roof above it there.

    When there are roofs on several sides, the first one in the order of `DIRECTIONS` counts.
    """
    top = next(
        tile
        for dx, dy in DIRECTIONS
        for tile in sorted(roof)
        if tile[:2] == (foot.x + dx, foot.y + dy) and tile.level > foot.level
    )
    return Link(a=foot, b=top, kind="ladder", cost=LADDER_COST * (top.level - foot.level))


def _roofs(building: Building) -> Iterator[tuple[int, Sequence[str]]]:
    """List the drawings of what is above each floor, each with the level that puts it on."""
    yield 1, building.roof
    for level, storey in enumerate(building.upper, start=2):
        yield level, storey.roof


def _tiles_above(building: Building) -> Iterator[Tile]:
    """List the tiles of a building above its ground floor, with those of its roof."""
    for level, letters in _roofs(building):
        for y, row in enumerate(letters):
            for x, letter in enumerate(row):
                if letter == STAIRS:
                    relief = building.upper[level - 1].relief
                    low, up, rise = _stair(letters, relief, x, y)
                    yield Tile(x, y, level, letter, STOREY * level + low, up, rise)
                elif letter not in (NOTHING, HOLE):
                    yield Tile(x, y, level, letter, STOREY * level)


def _indoors(building: Building) -> Iterator[Position]:
    """List every place under the roof of a building, even where a floor has a hole."""
    for level, letters in _roofs(building):
        for y, row in enumerate(letters):
            for x, letter in enumerate(row):
                if letter != NOTHING:
                    yield Position(x, y, level - 1)


def _structures(
    buildings: Sequence[Building],
    ground: Sequence[str],
    obstacles: Sequence[ObstacleData],
    links: Sequence[Link],
) -> Iterator[Structure]:
    """Work out what belongs to each building. A wall that two of them share goes to the first."""
    taken: set[int] = set()
    for building in buildings:
        above = [tile.position for tile in _tiles_above(building)]
        inside = list(_indoors(building))
        floors = [at for at in inside if not at.level and ground[at.y][at.x] != NOTHING]
        # A wall beside a hole in a floor belongs to the building too.
        own = {*floors, *above, *(at for at in inside if at.level)}
        parts = [
            obstacle
            for obstacle in obstacles
            if obstacle.id not in taken and not own.isdisjoint(_tiles_at(obstacle))
        ]
        taken.update(part.id for part in parts)
        supports = tuple(part.id for part in parts if _is_support(part))
        yield Structure(
            name=building.name,
            tiles=(*floors, *above),
            obstacles=tuple(part.id for part in parts),
            links=tuple(number for number, link in enumerate(links) if link.b in own),
            supports=supports,
            # It comes down when more than half of them are gone.
            needs=(len(supports) + 1) // 2 if len(supports) >= FEWEST_SUPPORTS else 0,
        )


def _is_support(obstacle: ObstacleData) -> bool:
    """Say whether part of a building carries it.

    That is a wall, also a low one, a window or something as high as a wall, such as a pillar, if
    only an explosion breaks it.

    Only the ground floor counts, because everything above it stands on that. A door never does.
    """
    if obstacle.starts_open is not None:
        return False
    if obstacle.toughness != EXPLOSIONS or any(tile.level for tile in _tiles_at(obstacle)):
        return False
    return obstacle.height >= (HIGH if obstacle.edge is None else LOW)


def _with_swings(
    obstacles: Sequence[ObstacleData], indoors: set[Position]
) -> Iterator[ObstacleData]:
    """Let every door swing into the smaller of the two rooms it is between.

    Outdoors counts as larger than any room, so a door in an outer wall swings into the building.
    When both sides are equally large, a door swings to the south or east.
    """
    walls = {obstacle.edge for obstacle in obstacles if obstacle.edge}
    for obstacle in obstacles:
        if obstacle.starts_open is None:
            yield obstacle
        else:
            space = min(_tiles_at(obstacle), key=lambda tile: _room_size(tile, walls, indoors))
            yield replace(obstacle, swings_into=space)


def _room_size(tile: Position, walls: set[Edge], indoors: set[Position]) -> int:
    """Count the tiles somebody under a roof can get to without crossing an edge with a wall.

    Outdoors, return more than any room can have.
    """
    if tile not in indoors:
        return len(indoors) + 1
    found, queue = {tile}, [tile]
    while queue:
        here = queue.pop()
        for dx, dy in DIRECTIONS:
            beside = Position(here.x + dx, here.y + dy, here.level)
            is_open = beside in indoors and edge_beside(here, dx, dy) not in walls
            if is_open and beside not in found:
                found.add(beside)
                queue.append(beside)
    return len(found)


def _tiles_at(obstacle: ObstacleData) -> tuple[Position, ...]:
    """Return the tiles an obstacle stands on, or the two beside its edge.

    Of those two, the one to the south or east comes first.
    """
    if obstacle.edge is None:
        return obstacle.tiles
    x, y, level, axis = obstacle.edge
    across = Position(x - (axis == WEST_EDGE), y - (axis == NORTH_EDGE), level)
    return Position(x, y, level), across


type _Found = tuple[Kind, tuple[Position, ...] | Edge]


def _obstacle(number: int, found: _Found) -> ObstacleData:
    kind, place = found
    return ObstacleData(
        id=number,
        kind=kind.name,
        height=kind.height,
        crossable=kind.crossable,
        cover=kind.cover,
        hp=kind.hp,
        toughness=kind.toughness,
        glass=kind.glass,
        starts_open=kind.starts_open,
        swings_into=None,
        tiles=() if isinstance(place, Edge) else place,
        edge=place if isinstance(place, Edge) else None,
    )


def _obstacles(marks: Sequence[str], level: int) -> Iterable[_Found]:
    """List what a drawing has on tiles and edges, each at its first tile in reading order."""
    _check_joints(marks)
    joined: set[Position] = set()
    for row, line in enumerate(marks):
        for column, mark in enumerate(line):
            x, y = column // 2, row // 2
            on_column, on_row = column % 2 == 1, row % 2 == 1
            if on_column and on_row:
                if mark in BLOCKS and Position(x, y, level) not in joined:
                    tiles = _tiles_joined_to(Position(x, y, level), marks)
                    joined.update(tiles)
                    yield BLOCKS[mark], tiles
            elif on_column != on_row and mark in WALLS:
                yield WALLS[mark], Edge(x, y, level, NORTH_EDGE if on_column else WEST_EDGE)


def _tiles_joined_to(first: Position, marks: Sequence[str]) -> tuple[Position, ...]:
    """Return a tile and every tile that joints connect it to, in reading order."""
    found, queue = {first}, [first]
    while queue:
        x, y, level = queue.pop()
        for dx, dy in DIRECTIONS:
            beside = Position(x + dx, y + dy, level)
            if marks[2 * y + 1 + dy][2 * x + 1 + dx] == JOINT and beside not in found:
                found.add(beside)
                queue.append(beside)
    return tuple(sorted(found, key=lambda tile: (tile.y, tile.x)))


def _check_joints(marks: Sequence[str]) -> None:
    """Raise an error unless every joint is between two tiles with the same thing on them."""

    def thing(row: int, column: int) -> str:
        inside = 0 <= row < len(marks) and 0 <= column < len(marks[row])
        return marks[row][column] if inside else NOTHING

    for row, line in enumerate(marks):
        for column, mark in enumerate(line):
            down, across = column % 2, row % 2
            if mark == JOINT and down != across:
                before = thing(row - down, column - across)
                if before not in BLOCKS or before != thing(row + down, column + across):
                    raise ValueError(
                        f"The joint in column {column} of row {row} does not join one thing."
                    )


def _parapets(
    roof: set[Position], tiles: set[Position], walls: set[Edge], stairs: Iterable[Link]
) -> Iterable[_Found]:
    """Put a low wall around flat roofs, except where there is a wall or where stairs come up."""
    ways_up = {(link.a[:2], link.b) for link in stairs}
    for tile in sorted(roof):
        for dx, dy in DIRECTIONS:
            beside = Position(tile.x + dx, tile.y + dy, tile.level)
            edge = edge_beside(tile, dx, dy)
            if beside not in tiles and edge not in walls and (beside[:2], tile) not in ways_up:
                yield PARAPET, edge
