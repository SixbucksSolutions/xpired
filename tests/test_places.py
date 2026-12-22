"""Checks every drawing in `xpired.places`. Pick one file with `-k`, such as `-k farm`."""

import pkgutil
from importlib import import_module

import pytest

import xpired.places
from xpired.drawing import BLOCKS, GRASS, INDOORS, LADDER, WALLS, WAYS, to_map, turn
from xpired.grid import BattleMap, Position
from xpired.places.place import LONGEST, Place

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
    names = [place.name for _, place in FOUND]
    assert sorted(names) == sorted(set(names))
    ways = [{tuple(turn(place.rows, way)) for way in range(WAYS)} for _, place in FOUND]
    assert sum(map(len, ways)) == len({drawing for facing in ways for drawing in facing})


@drawn
def test_every_letter_is_in_a_place_where_it_means_something(place: Place) -> None:
    height, width = len(place.rows), len(place.rows[0])
    assert height % 2 == 1
    assert width % 2 == 1
    assert max(height, width) // 2 <= LONGEST
    for y, row in enumerate(place.rows):
        for x, letter in enumerate(row):
            on_tile, on_corner = x % 2 == 1 and y % 2 == 1, x % 2 == 0 and y % 2 == 0
            allowed = {*BLOCKS, GRASS, LADDER} if on_tile else {"+"} if on_corner else {*WALLS}
            assert letter in {*allowed, " "}, f"{letter} in column {x} of row {y}"


@drawn
def test_every_part_can_be_reached(place: Place) -> None:
    wide, tall = len(place.rows[0]) // 2 + 2, len(place.rows) // 2 + 2
    ground = [[GRASS] * wide for _ in range(tall)]
    for y, row in enumerate(place.rows[1::2], start=1):
        for x, letter in enumerate(row[1::2], start=1):
            if place.roof and letter not in {GRASS, LADDER}:
                ground[y][x] = INDOORS
    blank = " " * (2 * wide + 1)
    marks = [blank, blank, *(f"  {row}  " for row in place.rows), blank, blank]
    battle_map = BattleMap(to_map("Test", ["".join(row) for row in ground], marks))
    reached = battle_map.reach(Position(0, 0, 0))
    missed = battle_map.floors - battle_map.blocked - set(reached)
    assert not missed, f"Nobody can get to {sorted(missed)}, counted with a tile around the place"
    assert place.roof == any(tile.level for tile in reached)
