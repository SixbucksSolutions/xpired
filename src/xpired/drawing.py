"""Maps as text drawings, which are easy to write by hand, turn around and print.

A drawing of W by H tiles has 2W + 1 columns and 2H + 1 rows. Tiles are at odd columns
and odd rows, and the edges between them are at the places in between, so this is a room
of two tiles with a window on its left, a hay bale and a doorway on its right:

    +-+-+
    wh
    +-+-+

A dot on the edge between two tiles with the same letter says that one thing stands on both.
So `V.V V` is a long van beside a short one.

A relief is a drawing with one letter for each tile, which says how high the ground is there. A
`+` is level with most of the map, a digit is that much higher and a `-` is a ditch 4 deep. An arrow
is a slope and points up. It rises evenly from the tile behind it to the one ahead, and so do
several arrows in a row. This is a hill 8 high with a slope on its left and a cliff on its right:

    +>>88+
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
    NOTHING,
    POOR_COVER,
    STOREY,
    UNBREAKABLE,
    WEST_EDGE,
    Edge,
    Level,
    Link,
    MapData,
    ObstacleData,
    Position,
    Slope,
    Structure,
    TerrainType,
    edge_beside,
    positions,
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

# What each letter means to the rules: whether anybody can stand there, and what a step costs.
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
    )
}

# The letters of a relief.
LEVEL = "+"
DITCH = "-"
HEIGHTS = {LEVEL: 0, DITCH: -LOW} | {str(height): height for height in range(1, 10)}
# Slopes, by which way is up, in the order of `DIRECTIONS`.
ARROWS = "^>v<"

# What it costs to climb a ladder up or down.
LADDER_COST = 4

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


class Building(NamedTuple):
    """The name of a building and a drawing of its roof, as large as the whole map."""

    name: str
    roof: Sequence[str]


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


def _turned_arrow(arrow: str, way: int) -> str:
    dx, dy = DIRECTIONS[ARROWS.index(arrow)]
    if way & 4:
        dx, dy = dy, dx
    return ARROWS[DIRECTIONS.index((-dx if way & 1 else dx, -dy if way & 2 else dy))]


def places(marks: Sequence[str], mark: str) -> list[Position]:
    """Return every tile with a mark on it, in reading order."""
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
    slopes = {(slope.x, slope.y): (height, slope) for height, slope in _slopes(relief)}
    heights = tuple(
        tuple(
            slopes[x, y][0] if (x, y) in slopes else HEIGHTS[letter] for x, letter in enumerate(row)
        )
        for y, row in enumerate(relief)
    )
    bottom = _level(ground, 0)
    letters = {tile: letter for building in buildings for tile, letter in _roof_of(building)}
    roof = [
        "".join(letters.get(Position(x, y, 1), NOTHING) for x in range(len(row)))
        for y, row in enumerate(ground)
    ]
    on_roof = set(letters)
    used = {letter for row in (*ground, *roof) for letter in row}
    obstacles = tuple(
        _obstacle(number, found)
        for number, found in enumerate([*_obstacles(marks), *_parapets(on_roof)], start=1)
    )
    obstacles = tuple(_with_swings(obstacles, on_roof))
    links = tuple(
        Link(a=foot, b=next(_roof_beside(foot, on_roof)), kind="ladder", cost=LADDER_COST)
        for foot in places(marks, LADDER)
    )
    return MapData(
        name=name,
        width=len(ground[0]),
        height=len(ground),
        terrain=tuple(kind for letter, kind in TERRAIN.items() if letter in used),
        levels=(replace(bottom, heights=heights or bottom.heights), _level(roof, STOREY)),
        slopes=tuple(slope for _, slope in slopes.values()),
        obstacles=obstacles,
        links=links,
        structures=tuple(_structures(buildings, ground, obstacles, links)),
    )


def _slopes(relief: Sequence[str]) -> Iterator[tuple[int, Slope]]:
    """List the slopes of a relief, each with the height of its low side."""
    for y, row in enumerate(relief):
        for x, letter in enumerate(row):
            if letter in ARROWS:
                up = ARROWS.index(letter)
                dx, dy = DIRECTIONS[up]
                behind, low = _end_of_slope(relief, x, y, -dx, -dy)
                ahead, high = _end_of_slope(relief, x, y, dx, dy)
                rise, rest = divmod(high - low, behind + ahead - 1)
                if rise <= 0 or rise % 2 or rest:
                    raise ValueError(
                        f"The slope at {x}, {y} cannot rise evenly from {low} to {high}."
                    )
                yield low + rise * (behind - 1), Slope(x, y, 0, up, rise)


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


def _roof_of(building: Building) -> Iterator[tuple[Position, str]]:
    """List the tiles of a roof, each with the letter of what it is made of."""
    return positions(_level(building.roof, STOREY), 1)


def _structures(
    buildings: Sequence[Building],
    ground: Sequence[str],
    obstacles: Sequence[ObstacleData],
    links: Sequence[Link],
) -> Iterator[Structure]:
    """Work out what belongs to each building. A wall that two of them share goes to the first."""
    taken: set[int] = set()
    for building in buildings:
        roof = [tile for tile, _ in _roof_of(building)]
        floors = [Position(x, y, 0) for x, y, _ in roof if ground[y][x] != NOTHING]
        tiles = {*floors, *roof}
        parts = [
            obstacle
            for obstacle in obstacles
            if obstacle.id not in taken and not tiles.isdisjoint(_tiles_at(obstacle))
        ]
        taken.update(part.id for part in parts)
        supports = tuple(part.id for part in parts if _is_support(part))
        yield Structure(
            name=building.name,
            tiles=(*floors, *roof),
            obstacles=tuple(part.id for part in parts),
            links=tuple(number for number, link in enumerate(links) if link.b in tiles),
            supports=supports,
            # It comes down when more than half of them are gone.
            needs=(len(supports) + 1) // 2 if len(supports) >= FEWEST_SUPPORTS else 0,
        )


def _is_support(obstacle: ObstacleData) -> bool:
    """Say whether part of a building carries it: a solid wall, a window in one, or a pillar.

    Only the ground floor counts, because everything above it stands on that. A door never does.
    """
    if obstacle.starts_open is not None:
        return False
    if obstacle.toughness != EXPLOSIONS or any(tile.level for tile in _tiles_at(obstacle)):
        return False
    return obstacle.height >= (HIGH if obstacle.edge is None else LOW)


def _with_swings(obstacles: Sequence[ObstacleData], roof: set[Position]) -> Iterator[ObstacleData]:
    """Let every door swing into the smaller of the two rooms it is between.

    Outdoors counts as larger than any room, so a door in an outer wall swings into the building.
    When both sides are equally large, a door swings to the south or east.
    """
    walls = {obstacle.edge for obstacle in obstacles if obstacle.edge}
    for obstacle in obstacles:
        if obstacle.starts_open is None:
            yield obstacle
        else:
            space = min(_tiles_at(obstacle), key=lambda tile: _room_size(tile, walls, roof))
            yield replace(obstacle, swings_into=space)


def _room_size(tile: Position, walls: set[Edge], roof: set[Position]) -> int:
    """Count the tiles somebody under a roof can get to without crossing an edge with a wall.

    Outdoors, return more than any room can have.
    """

    def is_indoors(at: Position) -> bool:
        return at._replace(level=1) in roof

    if not is_indoors(tile):
        return len(roof) + 1
    found, queue = {tile}, [tile]
    while queue:
        here = queue.pop()
        for dx, dy in DIRECTIONS:
            beside = Position(here.x + dx, here.y + dy, here.level)
            is_open = is_indoors(beside) and edge_beside(here, dx, dy) not in walls
            if is_open and beside not in found:
                found.add(beside)
                queue.append(beside)
    return len(found)


def _tiles_at(obstacle: ObstacleData) -> tuple[Position, ...]:
    """Return the tiles an obstacle stands on, or the two on either side of its edge."""
    if obstacle.edge is None:
        return obstacle.tiles
    x, y, level, axis = obstacle.edge
    across = Position(x - (axis == WEST_EDGE), y - (axis == NORTH_EDGE), level)
    return Position(x, y, level), across


def _level(ground: Sequence[str], height: int) -> Level:
    """Lay out a level that is equally high everywhere."""
    return Level(
        ground=tuple(ground),
        heights=tuple(tuple(0 if at == NOTHING else height for at in row) for row in ground),
    )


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


def _obstacles(marks: Sequence[str]) -> Iterable[_Found]:
    """List what a drawing has on tiles and edges, each at its first tile in reading order."""
    _check_joints(marks)
    joined: set[Position] = set()
    for row, line in enumerate(marks):
        for column, mark in enumerate(line):
            x, y = column // 2, row // 2
            on_column, on_row = column % 2 == 1, row % 2 == 1
            if on_column and on_row:
                if mark in BLOCKS and Position(x, y, 0) not in joined:
                    tiles = _tiles_joined_to(Position(x, y, 0), marks)
                    joined.update(tiles)
                    yield BLOCKS[mark], tiles
            elif on_column != on_row and mark in WALLS:
                yield WALLS[mark], Edge(x, y, 0, NORTH_EDGE if on_column else WEST_EDGE)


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


def _parapets(roof: set[Position]) -> Iterable[_Found]:
    for tile in sorted(roof):
        for dx, dy in DIRECTIONS:
            if Position(tile.x + dx, tile.y + dy, 1) not in roof:
                yield PARAPET, edge_beside(tile, dx, dy)


def _roof_beside(foot: Position, roof: set[Position]) -> Iterator[Position]:
    beside = (Position(foot.x + dx, foot.y + dy, 1) for dx, dy in DIRECTIONS)
    return (tile for tile in beside if tile in roof)
