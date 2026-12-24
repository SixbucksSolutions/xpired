"""Checks every drawing in `xpired.places`. Pick one file with `-k`, such as `-k farm`."""

import pkgutil
from collections.abc import Collection, Iterator, Sequence
from importlib import import_module

import pytest

import xpired.places
from scenes import FLAT_HOUSE, STAIRS_UP_AND_UP
from xpired.battle_map import BattleMap
from xpired.drawing import (
    ARROWS,
    BLOCKS,
    COBBLES,
    DOORS,
    GRASS,
    HEIGHTS,
    HOLE,
    INDOORS,
    JOINT,
    LADDER,
    LEVEL,
    NOTHING,
    ROOF,
    SAND,
    STAIRS,
    STEEP_ROOF,
    WALLS,
    WATER,
    WAYS,
    Building,
    Storey,
    to_map,
    turn,
)
from xpired.map_data import (
    DIRECTIONS,
    HIGH,
    NORTH_EDGE,
    WEST_EDGE,
    MapData,
    Position,
)
from xpired.places.place import GAP, LONGEST, SAME, STAIR, Place, draw
from xpired.themes import THEMES

# Every place in every file. `pkgutil` lists the files in the folder, so that nobody can forget to
# add a new one here.
FOUND = [
    (module.name, place)
    for module in pkgutil.iter_modules(xpired.places.__path__)
    for place in vars(import_module(f"xpired.places.{module.name}")).values()
    if isinstance(place, Place)
]


def test_no_two_places_are_the_same() -> None:
    names = [(file, place.name) for file, place in FOUND]
    assert sorted(names) == sorted(set(names))
    # All ways to turn or mirror each drawing. If two places had one in common, they would be the
    # same place, and all of them together would have fewer.
    ways = [{tuple(turn(place.rows, way)) for way in range(WAYS)} for _, place in FOUND]
    assert sum(map(len, ways)) == len({drawing for facing in ways for drawing in facing})


def test_every_place_is_on_some_map() -> None:
    used = {place for theme in THEMES for place in (*theme.main, *theme.others)}
    assert not [f"{file}-{place.name}" for file, place in FOUND if place not in used]


def test_a_place_can_bring_its_own_ground() -> None:
    drawing = "+ + . + +\n d       \n+ + + + +"
    assert draw("Shed", drawing, roof=True, yard=SAND).ground == (2 * INDOORS + SAND + INDOORS,)
    assert draw("Yard", drawing, roof=False, yard=SAND).ground == (4 * SAND,)
    assert draw("Yard", drawing, roof=False).ground == (4 * SAME,)


def test_the_roof_does_not_depend_on_the_ground() -> None:
    drawing = "+ + . + +\n d       \n+ + + + +"
    stable = draw("Stable", drawing, roof=True, yard=INDOORS, floor=COBBLES)
    assert stable.ground == (2 * COBBLES + INDOORS + COBBLES,)
    assert stable.roof == (2 * ROOF + NOTHING + ROOF,)
    assert draw("Yard", drawing, roof=False, yard=INDOORS).roof == (4 * NOTHING,)


def test_only_boats_beside_water_float() -> None:
    drawing = "+ + + + + +\n N ~ N   N \n+ + + + + +"
    assert draw("Landing", drawing, roof=False, yard=SAND).ground == (3 * WATER + 2 * SAND,)


def test_a_corner_says_how_high_its_tile_is() -> None:
    drawing = "< - 8 + . +\n  t        \n+-+-+-+-+-+"
    assert draw("Hill", drawing, roof=False).relief == ("<-8++",)


def test_a_steep_roof_keeps_everybody_off() -> None:
    tent = draw("Tent", "+{+ +\n{   {\n+{+{+", roof=True, steep=True)
    assert tent.roof == (2 * STEEP_ROOF,)
    assert not any(at.level for at in BattleMap(whole_map(tent)).floors)


HALL = (
    """
  +->->-+-+
 .|  U U  |
  +       +
 .|      d|
  +-+ +-+-+
""",
    """
  +-+-+-+-+
 .|  : :  |
  +     +(+
 .|:    |.
  +-+-+-+ +
""",
)


def test_a_place_has_a_drawing_for_every_floor() -> None:
    with pytest.raises(ValueError, match="same size"):
        draw("Hall", HALL[0], HALL[1] + "+\n", roof=True)
    hall = draw("Hall", *HALL, roof=True)
    assert hall.ground == (SAME + INDOORS + 2 * STAIRS + INDOORS, SAME + 4 * INDOORS)
    # There is a hole over the stairs and over part of the room, and a terrace in the corner.
    assert hall.roof == (
        NOTHING + INDOORS + 2 * HOLE + INDOORS,
        NOTHING + HOLE + 2 * INDOORS + ROOF,
    )
    (above,) = hall.upper
    assert above.roof == (NOTHING + 4 * ROOF, NOTHING + 3 * ROOF + NOTHING)


def test_stairs_need_a_hole_above_them() -> None:
    with pytest.raises(ValueError, match="no hole"):
        draw("Hall", HALL[0], HALL[1].replace(": :", ":  "), roof=True)


@pytest.mark.parametrize(
    "place", [place for _, place in FOUND], ids=[f"{file}-{place.name}" for file, place in FOUND]
)
def test_a_place_is_drawn_without_mistakes(place: Place) -> None:
    problems = [*misplaced_letters(place)]
    # A map of a place whose letters are wrong says little about what else is.
    if not problems:
        data = whole_map(place)
        problems += [
            *bad_doors(place),
            *open_edges_upstairs(place),
            *walls_through_a_floor(place),
            *doors_to_a_single_tile(data),
            *unreachable_parts(place, data),
        ]
    assert not problems, "\n".join(problems)


def test_the_houses_of_the_rare_battles_have_no_letter_in_a_wrong_place() -> None:
    # `draw` ignores such a letter. So a battle on some stairs could have none, and nobody would
    # know.
    for house in (FLAT_HOUSE, STAIRS_UP_AND_UP):
        assert not [*misplaced_letters(house)]


def misplaced_letters(place: Place) -> Iterator[str]:
    """List every letter that means nothing where it is, as when a row is shifted.

    In a drawing, tiles are at odd columns of odd rows. An edge between two tiles has one odd number
    and one even one, and a corner has two even ones. All checks in this file use that.
    `xpired/drawing.py` explains more.
    """
    height, width = len(place.rows), len(place.rows[0])
    if height % 2 == 0 or width % 2 == 0:
        yield f"{width} columns and {height} rows are not whole tiles with their edges"
        return
    if max(height, width) // 2 > LONGEST:
        yield f"It is longer than {LONGEST} tiles"
    for level, rows in enumerate(pages_of(place)):
        for y, row in enumerate(rows):
            for x, letter in enumerate(row):
                where = f"{letter} in column {x} of row {y} on level {level}"
                if letter == JOINT and x % 2 != y % 2:
                    # The two tiles that a joint is between. They have to be the same thing.
                    sides = {
                        _letter(rows, x - y % 2, y - x % 2),
                        _letter(rows, x + y % 2, y + x % 2),
                    }
                    if len(sides) != 1 or not sides <= BLOCKS.keys():
                        yield f"The joint {where} does not join one thing"
                elif letter not in {" ", *_letters_at(rows, x, y, level)}:
                    yield f"{where} means nothing there"


def _letters_at(rows: Sequence[str], x: int, y: int, level: int) -> Collection[str]:
    if x % 2 and y % 2:
        return {*BLOCKS, GRASS, LADDER, STAIR, GAP if level else WATER}
    if x % 2 or y % 2:
        return WALLS
    if level == 0:
        return {"+", GRASS, *ARROWS, *HEIGHTS} if _letter(rows, x + 1, y + 1, "") else {"+", GRASS}
    # Upstairs, only stairs slope.
    return {"+", GRASS, *(ARROWS if _letter(rows, x + 1, y + 1) == STAIR else "")}


def bad_doors(place: Place) -> Iterator[str]:
    """List every door that is in no wall, in no building or blocked."""
    for level, (rows, roof) in enumerate(zip(pages_of(place), roofs_of(place), strict=True)):
        for x, y in _edges_with(rows, DOORS):
            where = f"The door in column {x} of row {y} on level {level}"
            # In which direction the wall of the door runs: 1, 0 is from west to east. So the
            # corners at its two ends are one step along that, and the tiles on its two sides are
            # one step across.
            along_x, along_y = x % 2, y % 2
            for end in (-1, 1):
                corner_x, corner_y = x + end * along_x, y + end * along_y
                around = {_letter(rows, corner_x + dx, corner_y + dy) for dx, dy in DIRECTIONS}
                if not (around - {rows[y][x]}) & (WALLS.keys() - DOORS):
                    yield f"{where} has no wall beside it"
                # Nobody could go through it if something stood right behind it.
                if _letter(rows, x + end * along_y, y + end * along_x) in {*BLOCKS, WATER, GAP}:
                    yield f"{where} is blocked"
            if not any(is_covered(roof, at) for at in _beside(x, y)):
                yield f"{where} is in no building"


def open_edges_upstairs(place: Place) -> Iterator[str]:
    """List where somebody could walk off an upper floor. A gap can lead out to a roof."""
    for level, storey in enumerate(place.upper, start=1):
        below = roofs_of(place)[level - 1]
        for x, y in _edges_with(storey.marks, {" ", JOINT}):
            outside = [at for at in _beside(x, y) if not is_covered(storey.roof, at)]
            if len(outside) == 1 and not is_covered(below, outside[0]):
                yield f"Column {x} of row {y} on level {level} needs a wall, or people fall off"


def walls_through_a_floor(place: Place) -> Iterator[str]:
    """List the walls beside stairs that stick out through the floor above."""
    pages, roofs = pages_of(place), roofs_of(place)
    high = {letter for letter in WALLS if WALLS[letter].height >= HIGH}
    for level, rows in enumerate(pages):
        for x, y in _edges_with(rows, high):
            sides = _beside(x, y)
            beside_stairs = any(_letter(rows, 2 * a + 1, 2 * b + 1) == STAIR for a, b in sides)
            if beside_stairs and all(is_covered(roofs[level], at) for at in sides):
                above = pages[level + 1][y][x] if level + 1 < len(pages) else " "
                if above not in WALLS:
                    yield f"The wall in column {x} of row {y} on level {level} stands on stairs"


def doors_to_a_single_tile(data: MapData) -> Iterator[str]:
    """List the doors where furniture leaves no way to go on without using them again."""
    paths = BattleMap(data).paths
    for door in data.obstacles:
        if door.starts_open is not None and door.edge is not None:
            x, y, level, axis = door.edge
            here = Position(x, y, level)
            behind = Position(x - (axis == WEST_EDGE), y - (axis == NORTH_EDGE), level)
            for side, other in ((here, behind), (behind, here)):
                if len(paths.reach(side, avoid=frozenset({other}))) == 1:
                    yield f"A door leads only to {side}, counted with a tile around the place"


def unreachable_parts(place: Place, data: MapData) -> Iterator[str]:
    battle_map = BattleMap(data)
    reached = battle_map.paths.reach(Position(0, 0, 0))
    if missed := battle_map.floors - battle_map.blocked - set(reached):
        yield f"Nobody can get to {sorted(missed)}, counted with a tile around the place"
    # Every floor has somewhere to stand, and so has a flat roof.
    for level, roof in enumerate(roofs_of(place), start=1):
        letters = set("".join(roof)) - {NOTHING, HOLE, STEEP_ROOF}
        found = {battle_map.tiles[at].terrain for at in reached if at.level == level}
        if found != letters:
            yield f"On level {level}, people get to {found} and not to all of {letters}"


def pages_of(place: Place) -> list[Sequence[str]]:
    """Return the drawings of a place, from the ground up."""
    return [place.rows, *(storey.marks for storey in place.upper)]


def roofs_of(place: Place) -> list[Sequence[str]]:
    return [place.roof, *(storey.roof for storey in place.upper)]


def is_covered(roof: Sequence[str], tile: tuple[int, int]) -> bool:
    x, y = tile
    return 0 <= y < len(roof) and 0 <= x < len(roof[y]) and roof[y][x] != NOTHING


def _letter(rows: Sequence[str], x: int, y: int, outside: str = " ") -> str:
    return rows[y][x] if 0 <= y < len(rows) and 0 <= x < len(rows[y]) else outside


def _edges_with(rows: Sequence[str], letters: Collection[str]) -> Iterator[tuple[int, int]]:
    """List where some letters are between two tiles. On tiles, the same ones mean blocks."""
    for y, row in enumerate(rows):
        for x in range(1 - y % 2, len(row), 2):
            if row[x] in letters:
                yield x, y


def _beside(x: int, y: int) -> tuple[tuple[int, int], tuple[int, int]]:
    """Return the tiles on both sides of an edge, counted in tiles and not in letters."""
    return (x // 2, y // 2), (x // 2 - y % 2, y // 2 - x % 2)


def whole_map(place: Place) -> MapData:
    """Return a map with nothing but a place, and one tile of grass around it."""
    ground = [row.replace(SAME, GRASS) for row in place.ground]
    upper = [
        Storey(_surrounded(marks, " ", 2), _surrounded(relief, LEVEL), _surrounded(roof, NOTHING))
        for marks, relief, roof in place.upper
    ]
    building = Building(place.name, _surrounded(place.roof, NOTHING), upper)
    marks, relief = _surrounded(place.rows, " ", 2), _surrounded(place.relief, LEVEL)
    return to_map("Test", _surrounded(ground, GRASS), marks, [building], relief)


def _surrounded(rows: Sequence[str], letter: str, border: int = 1) -> list[str]:
    blank = letter * (len(rows[0]) + 2 * border)
    middle = [f"{letter * border}{row}{letter * border}" for row in rows]
    return [*[blank] * border, *middle, *[blank] * border]
