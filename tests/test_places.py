"""Checks every drawing in `xpired.places`. Pick one file with `-k`, such as `-k farm`."""

import pkgutil
from collections.abc import Collection, Iterator, Sequence
from importlib import import_module

import pytest

import xpired.places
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
    PARAPET,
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
    turn_relief,
    turn_storey,
)
from xpired.map_data import (
    DIRECTIONS,
    HIGH,
    NORTH_EDGE,
    UNBREAKABLE,
    WEST_EDGE,
    MapData,
    Position,
)
from xpired.places.place import GAP, LONGEST, SAME, STAIR, Place, draw
from xpired.themes import THEMES

FOUND = [
    (module.name, place)
    for module in pkgutil.iter_modules(xpired.places.__path__)
    for place in vars(import_module(f"xpired.places.{module.name}")).values()
    if isinstance(place, Place)
]
drawn = pytest.mark.parametrize(
    "place", [place for _, place in FOUND], ids=[f"{file}-{place.name}" for file, place in FOUND]
)


def test_no_two_places_are_the_same() -> None:
    names = [(file, place.name) for file, place in FOUND]
    assert sorted(names) == sorted(set(names))
    ways = [{tuple(turn(place.rows, way)) for way in range(WAYS)} for _, place in FOUND]
    assert sum(map(len, ways)) == len({drawing for facing in ways for drawing in facing})


def test_only_what_nothing_can_break_has_no_hp() -> None:
    for kind in (*WALLS.values(), *BLOCKS.values(), PARAPET):
        assert (kind.hp == 0) == (kind.toughness == UNBREAKABLE), kind.name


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
    battle_map = BattleMap(whole_map(tent))
    assert not any(at.level for at in battle_map.floors)
    inside, outside = Position(1, 1, 0), Position(1, 1, 1)
    assert outside in battle_map.tiles
    assert not battle_map.sight.can_see(inside, outside)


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


@drawn
def test_every_letter_is_in_a_place_where_it_means_something(place: Place) -> None:
    height, width = len(place.rows), len(place.rows[0])
    assert height % 2 == 1
    assert width % 2 == 1
    assert max(height, width) // 2 <= LONGEST
    for level, rows in enumerate(pages_of(place)):
        for y, row in enumerate(rows):
            for x, letter in enumerate(row):
                where = f"{letter} in column {x} of row {y} on level {level}"
                on_tile, on_corner = x % 2 == 1 and y % 2 == 1, x % 2 == 0 and y % 2 == 0
                allowed = {*WALLS}
                if on_tile:
                    allowed = {*BLOCKS, GRASS, LADDER, STAIR, GAP if level else WATER}
                elif on_corner:
                    allowed = {"+", GRASS}
                    if x + 1 < width and y + 1 < height:
                        # Upstairs, only stairs slope.
                        stairs = rows[y + 1][x + 1] == STAIR
                        allowed |= {*ARROWS} if stairs or not level else set()
                        allowed |= {*HEIGHTS} if not level else set()
                elif letter == JOINT:
                    sides = {rows[y - x % 2][x - y % 2], rows[y + x % 2][x + y % 2]}
                    assert len(sides) == 1, f"The joint {where} joins two things"
                    assert sides <= BLOCKS.keys()
                    continue
                assert letter in {*allowed, " "}, where


@drawn
def test_every_door_is_in_a_wall_and_leads_somewhere(place: Place) -> None:
    for level, (rows, roof) in enumerate(zip(pages_of(place), roofs_of(place), strict=True)):
        for x, y in _edges_with(rows, DOORS):
            where = f"The door in column {x} of row {y} on level {level}"
            along_x, along_y = x % 2, y % 2
            for end in (-1, 1):
                corner_x, corner_y = x + end * along_x, y + end * along_y
                around = {_letter(rows, corner_x + dx, corner_y + dy) for dx, dy in DIRECTIONS}
                others = around - {rows[y][x]}
                assert others & (WALLS.keys() - DOORS), f"{where} has no wall beside it"
                # Nobody could go through it if something stood right behind it.
                beside = _letter(rows, x + end * along_y, y + end * along_x)
                assert beside not in {*BLOCKS, WATER, GAP}, f"{where} is blocked"
            assert any(is_covered(roof, at) for at in _beside(x, y)), f"{where} is in no building"


@drawn
def test_nobody_can_walk_off_an_upper_floor(place: Place) -> None:
    """A room upstairs has something around it, but a gap can lead out to a roof."""
    for level, storey in enumerate(place.upper, start=1):
        below = roofs_of(place)[level - 1]
        height, width = len(storey.marks), len(storey.marks[0])
        edges = ((x, y) for y in range(height) for x in range(width) if x % 2 != y % 2)
        for x, y in edges:
            sides = _beside(x, y)
            outside = [at for at in sides if not is_covered(storey.roof, at)]
            if len(outside) == 1 and not is_covered(below, outside[0]):
                where = f"column {x} of row {y} on level {level}"
                assert storey.marks[y][x] in WALLS, f"There is nothing in {where}"


@drawn
def test_no_wall_beside_stairs_sticks_out_through_the_floor_above(place: Place) -> None:
    pages, roofs = pages_of(place), roofs_of(place)
    for level, rows in enumerate(pages):
        for x, y in _edges_with(rows, {letter for letter in WALLS if WALLS[letter].height >= HIGH}):
            beside_stairs = any(
                _letter(rows, 2 * a + 1, 2 * b + 1) == STAIR for a, b in _beside(x, y)
            )
            if beside_stairs and all(is_covered(roofs[level], at) for at in _beside(x, y)):
                above = pages[level + 1][y][x] if level + 1 < len(pages) else " "
                assert above in WALLS, f"Column {x} of row {y} on level {level}"


@drawn
def test_no_door_leads_to_a_single_tile(place: Place) -> None:
    data = whole_map(place)
    paths = BattleMap(data).paths
    for door in data.obstacles:
        if door.starts_open is None:
            continue
        assert door.edge is not None
        x, y, level, axis = door.edge
        sides = (
            Position(x, y, level),
            Position(x - (axis == WEST_EDGE), y - (axis == NORTH_EDGE), level),
        )
        for here, behind in (sides, sides[::-1]):
            # Furniture must leave room to go somewhere without using the door again.
            room = paths.reach(here, avoid=frozenset({behind}))
            assert len(room) > 1, f"{here}, counted with a tile around the place"


@drawn
def test_every_door_of_a_turned_place_swings_into_the_building(place: Place) -> None:
    _, _, building, _ = _with_a_border(place)
    for way in range(WAYS):
        roofs = [turn(roof, way) for roof in (building.roof, *(one.roof for one in building.upper))]
        doors = [each for each in whole_map(place, way).obstacles if each.starts_open is not None]
        assert len(doors) == sum(len(list(_edges_with(rows, DOORS))) for rows in pages_of(place))
        for door in doors:
            assert door.edge is not None
            assert door.swings_into is not None
            x, y, level, axis = door.edge
            sides = {(x, y), (x - (axis == WEST_EDGE), y - (axis == NORTH_EDGE))}
            into = door.swings_into
            assert (into.x, into.y) in sides
            assert into.level == level
            assert roofs[level][into.y][into.x] != NOTHING, f"Way {way}, {door.edge}"


@drawn
def test_every_part_can_be_reached(place: Place) -> None:
    battle_map = BattleMap(whole_map(place))
    reached = battle_map.paths.reach(Position(0, 0, 0))
    missed = battle_map.floors - battle_map.blocked - set(reached)
    assert not missed, f"Nobody can get to {sorted(missed)}, counted with a tile around the place"
    # Every floor has somewhere to stand, and so has a flat roof.
    for level, roof in enumerate(roofs_of(place), start=1):
        letters = set("".join(roof)) - {NOTHING, HOLE, STEEP_ROOF}
        found = {battle_map.tiles[at].terrain for at in reached if at.level == level}
        assert found == letters, level


def pages_of(place: Place) -> list[Sequence[str]]:
    """Return the drawings of a place, from the ground up."""
    return [place.rows, *(storey.marks for storey in place.upper)]


def roofs_of(place: Place) -> list[Sequence[str]]:
    return [place.roof, *(storey.roof for storey in place.upper)]


def is_covered(roof: Sequence[str], tile: tuple[int, int]) -> bool:
    x, y = tile
    return 0 <= y < len(roof) and 0 <= x < len(roof[y]) and roof[y][x] != NOTHING


def _letter(rows: Sequence[str], x: int, y: int) -> str:
    return rows[y][x] if 0 <= y < len(rows) and 0 <= x < len(rows[y]) else " "


def _edges_with(rows: Sequence[str], letters: Collection[str]) -> Iterator[tuple[int, int]]:
    """List where some letters are between two tiles. On tiles, the same ones mean blocks."""
    for y, row in enumerate(rows):
        for x in range(1 - y % 2, len(row), 2):
            if row[x] in letters:
                yield x, y


def _beside(x: int, y: int) -> tuple[tuple[int, int], tuple[int, int]]:
    """Return the tiles on both sides of an edge in a drawing."""
    return (x // 2, y // 2), (x // 2 - y % 2, y // 2 - x % 2)


def whole_map(place: Place, way: int = 0) -> MapData:
    """Return a map with nothing but a place that faces one way, and grass around it."""
    ground, marks, building, relief = _with_a_border(place)
    upper = [turn_storey(storey, way) for storey in building.upper]
    turned = Building(building.name, turn(building.roof, way), upper)
    return to_map("Test", turn(ground, way), turn(marks, way), [turned], turn_relief(relief, way))


def _with_a_border(place: Place) -> tuple[list[str], list[str], Building, list[str]]:
    """Put one tile of grass around a place, so that it is a whole map."""
    ground = [row.replace(SAME, GRASS) for row in place.ground]
    upper = [
        Storey(_surrounded(marks, " ", 2), _surrounded(relief, LEVEL), _surrounded(roof, NOTHING))
        for marks, relief, roof in place.upper
    ]
    building = Building(place.name, _surrounded(place.roof, NOTHING), upper)
    return (
        _surrounded(ground, GRASS),
        _surrounded(place.rows, " ", 2),
        building,
        _surrounded(place.relief, LEVEL),
    )


def _surrounded(rows: Sequence[str], letter: str, border: int = 1) -> list[str]:
    blank = letter * (len(rows[0]) + 2 * border)
    middle = [f"{letter * border}{row}{letter * border}" for row in rows]
    return [*[blank] * border, *middle, *[blank] * border]
