"""Checks every drawing in `xpired.places`. Pick one file with `-k`, such as `-k farm`."""

import pkgutil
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
    INDOORS,
    JOINT,
    LADDER,
    LEVEL,
    NOTHING,
    PARAPET,
    ROOF,
    SAND,
    WALLS,
    WATER,
    WAYS,
    Building,
    to_map,
    turn,
    turn_relief,
)
from xpired.map_data import DIRECTIONS, NORTH_EDGE, UNBREAKABLE, WEST_EDGE, Position
from xpired.places.place import LONGEST, SAME, Place, draw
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


@drawn
def test_every_letter_is_in_a_place_where_it_means_something(place: Place) -> None:
    height, width = len(place.rows), len(place.rows[0])
    assert height % 2 == 1
    assert width % 2 == 1
    assert max(height, width) // 2 <= LONGEST
    for y, row in enumerate(place.rows):
        for x, letter in enumerate(row):
            on_tile, on_corner = x % 2 == 1 and y % 2 == 1, x % 2 == 0 and y % 2 == 0
            allowed = {*BLOCKS, GRASS, LADDER, WATER} if on_tile else {*WALLS}
            if on_corner:
                allowed = {"+", GRASS}
                if x + 1 < width and y + 1 < height:
                    allowed |= {*HEIGHTS, *ARROWS}
            if letter == JOINT and x % 2 != y % 2:
                sides = {place.rows[y - x % 2][x - y % 2], place.rows[y + x % 2][x + y % 2]}
                assert len(sides) == 1, f"The joint in column {x} of row {y} joins two things"
                assert sides <= BLOCKS.keys()
                continue
            assert letter in {*allowed, " "}, f"{letter} in column {x} of row {y}"


@drawn
def test_every_door_is_in_a_wall_and_leads_somewhere(place: Place) -> None:
    def letter(x: int, y: int) -> str:
        inside = 0 <= y < len(place.rows) and 0 <= x < len(place.rows[0])
        return place.rows[y][x] if inside else " "

    for y, row in enumerate(place.rows):
        for x in [x for x, found in enumerate(row) if found in DOORS and x % 2 != y % 2]:
            where = f"The door in column {x} of row {y}"
            along_x, along_y = x % 2, y % 2
            for end in (-1, 1):
                corner_x, corner_y = x + end * along_x, y + end * along_y
                around = {letter(corner_x + dx, corner_y + dy) for dx, dy in DIRECTIONS}
                others = around - {row[x]}
                assert others & (WALLS.keys() - DOORS), f"{where} has no wall beside it"
                # Nobody could go through it if something stood right behind it.
                beside = letter(x + end * along_y, y + end * along_x)
                assert beside not in {*BLOCKS, WATER}, f"{where} is blocked"
            tiles = ((x // 2, y // 2), (x // 2 - along_y, y // 2 - along_x))
            covered = [
                place.roof[row][column] == ROOF
                for column, row in tiles
                if 0 <= row < len(place.roof) and 0 <= column < len(place.roof[0])
            ]
            assert any(covered), f"{where} does not belong to a building"


@drawn
def test_no_door_leads_to_a_single_tile(place: Place) -> None:
    ground, marks, building, relief = _with_a_border(place)
    data = to_map("Test", ground, marks, [building], relief)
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
    ground, marks, building, relief = _with_a_border(place)
    for way in range(WAYS):
        roof = turn(building.roof, way)
        data = to_map(
            "Test",
            turn(ground, way),
            turn(marks, way),
            [Building(place.name, roof)],
            turn_relief(relief, way),
        )
        doors = [obstacle for obstacle in data.obstacles if obstacle.starts_open is not None]
        assert len(doors) == sum(letter in DOORS for letter in _on_edges(place))
        for door in doors:
            assert door.edge is not None
            assert door.swings_into is not None
            x, y, _, axis = door.edge
            sides = {(x, y), (x - (axis == WEST_EDGE), y - (axis == NORTH_EDGE))}
            into = door.swings_into
            assert (into.x, into.y) in sides
            assert roof[into.y][into.x] != NOTHING, f"Way {way}, {door.edge}"


def _on_edges(place: Place) -> str:
    """Return what a drawing has between two tiles. On tiles, the same letters mean blocks."""
    return "".join(row[1 - y % 2 :: 2] for y, row in enumerate(place.rows))


@drawn
def test_every_part_can_be_reached(place: Place) -> None:
    ground, marks, building, relief = _with_a_border(place)
    battle_map = BattleMap(to_map("Test", ground, marks, [building], relief))
    reached = battle_map.paths.reach(Position(0, 0, 0))
    missed = battle_map.floors - battle_map.blocked - set(reached)
    assert not missed, f"Nobody can get to {sorted(missed)}, counted with a tile around the place"
    assert any(ROOF in row for row in place.roof) == any(tile.level for tile in reached)


def _with_a_border(place: Place) -> tuple[list[str], list[str], Building, list[str]]:
    """Put one tile of grass around a place, so that it is a whole map."""
    wide, tall = len(place.rows[0]) // 2 + 2, len(place.rows) // 2 + 2
    ground = [[GRASS] * wide for _ in range(tall)]
    for y, row in enumerate(place.ground, start=1):
        for x, letter in enumerate(row, start=1):
            ground[y][x] = letter if letter != SAME else GRASS
    blank = " " * (2 * wide + 1)
    marks = [blank, blank, *(f"  {row}  " for row in place.rows), blank, blank]
    blank_roof = NOTHING * wide
    roof = [blank_roof, *(f"{NOTHING}{row}{NOTHING}" for row in place.roof), blank_roof]
    building = Building(place.name, roof)
    level = LEVEL * wide
    relief = [level, *(f"{LEVEL}{row}{LEVEL}" for row in place.relief), level]
    return ["".join(row) for row in ground], marks, building, relief
