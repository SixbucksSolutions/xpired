from collections import Counter
from dataclasses import replace

import pytest
from hypothesis import given
from hypothesis import strategies as st

from helpers import ladder
from xpired import terrain
from xpired.battle import Battle
from xpired.battle_map import BattleMap
from xpired.bots import play
from xpired.dice import MAX_SEED
from xpired.drawing import (
    COBBLES,
    INDOORS,
    STREET,
    WATER,
    WAYS,
    Building,
    to_map,
    turn,
)
from xpired.map_data import LOW, LOW_COVER, NORTH_EDGE, WEST_EDGE, Edge, MapData, Position
from xpired.places.public import FIRE_STATION as GARAGE
from xpired.scenario import new_battle
from xpired.terrain import generate, problem_with
from xpired.themes import THEMES, TOWN

SEEDS = 1_000
PARTS = 10


@pytest.mark.parametrize("part", range(PARTS))
def test_every_map_can_be_played(part: int) -> None:
    for seed in range(part, SEEDS, PARTS):
        assert problem_with(generate(seed)) is None, seed


def test_nobody_sees_an_enemy_before_the_first_move() -> None:
    for seed in range(100):
        battle = Battle(new_battle(seed))
        assert not battle.spotted["soldiers"], seed
        assert not battle.spotted["aliens"], seed


@given(st.integers(0, MAX_SEED))
def test_a_seed_always_gives_the_same_map(seed: int) -> None:
    assert generate(seed) == generate(seed)


def test_maps_differ() -> None:
    terrains = [generate(seed) for seed in range(100)]
    assert len({terrain.map.obstacles for terrain in terrains}) == 100
    names = {terrain.map.name for terrain in terrains}
    for theme in THEMES:
        assert any(name.startswith(place.name) for name in names for place in theme.main)
    # Battles start from all four sides.
    sides = Counter(
        (start.x > terrain.map.width // 2, start.y > terrain.map.height // 2)
        for terrain in terrains
        for start in terrain.soldiers[:1]
    )
    assert len(sides) == 4


@pytest.mark.parametrize("way", range(WAYS))
def test_turning_a_map_changes_nothing_about_how_it_plays(way: int) -> None:
    ground = ["...~", ".__~", ".__."]
    marks = [
        "         ",
        "         ",
        "   - w   ",
        " L|      ",
        "         ",
        "  |    h ",
        "   - -   ",
    ]
    roof = ["    ", " ^^ ", " ^^ "]
    plain = BattleMap(to_map("Plain", ground, marks, [Building("Shed", roof)]))
    turned = BattleMap(
        to_map("Turned", turn(ground, way), turn(marks, way), [Building("Shed", turn(roof, way))])
    )
    for battle_map in (plain, turned):
        assert len(battle_map.floors) == 10 + 4
        assert len(battle_map.blocked) == 1
    costs = [
        sorted(
            cost
            for start in battle_map.floors
            for cost, _ in battle_map.paths.reach(start).values()
        )
        for battle_map in (plain, turned)
    ]
    assert costs[0] == costs[1]


def test_a_drawing_becomes_a_map() -> None:
    shed = to_map(
        "Shed",
        ["._", f".{WATER}"],
        [
            "   - ",
            " Lw  ",
            "     ",
            " h   ",
            "     ",
        ],
        [Building("Shed", [" ^", "  "])],
    )
    floors = BattleMap(shed).floors
    assert Position(1, 1, 0) not in floors
    assert Position(1, 0, 1) in floors
    assert shed.links == (ladder(Position(0, 0, 0), Position(1, 0, 1)),)
    found = {(o.kind, o.edge) for o in shed.obstacles if o.edge}
    assert ("wall", Edge(1, 0, 0, NORTH_EDGE)) in found
    assert ("window", Edge(1, 0, 0, WEST_EDGE)) in found
    assert sum(o.kind == "parapet" and o.height == LOW for o in shed.obstacles) == 4
    assert [o.tiles for o in shed.obstacles if o.tiles] == [(Position(0, 1, 0),)]


def structures_of(map_data: MapData) -> dict[str, tuple[Counter[int], Counter[str], int]]:
    """Count the tiles on each level, the kinds of obstacles and the ladders of each building."""
    kinds = {obstacle.id: obstacle.kind for obstacle in map_data.obstacles}
    return {
        structure.name: (
            Counter(tile.level for tile in structure.tiles),
            Counter(kinds[number] for number in structure.obstacles),
            len(structure.links),
        )
        for structure in map_data.structures
    }


@pytest.mark.parametrize("way", range(WAYS))
def test_buildings_that_touch_stay_apart(way: int) -> None:
    # A stable with a stone floor and a house share a wall. The hay and the fence are outside.
    ground = ["......", ".oo__.", "......"]
    marks = [
        "             ",
        "             ",
        "   - - - w   ",
        " L|h  |  d|hf",
        "   - - - -   ",
        "         L   ",
        "             ",
    ]
    stable = Building("Stable", ["      ", " ^^   ", "      "])
    house = Building("House", ["      ", "   ^^ ", "      "])
    buildings = [Building(name, turn(roof, way)) for name, roof in (stable, house)]
    map_data = to_map("Test", turn(ground, way), turn(marks, way), buildings)
    assert COBBLES in {kind.letter for kind in map_data.terrain}
    assert structures_of(map_data) == {
        "Stable": (Counter({0: 2, 1: 2}), Counter({"wall": 6, "hay bale": 1, "parapet": 5}), 1),
        "House": (
            Counter({0: 2, 1: 2}),
            Counter({"wall": 4, "window": 1, "table": 1, "parapet": 5}),
            1,
        ),
    }


def test_every_part_of_a_building_belongs_to_exactly_one() -> None:
    for seed in range(200):
        map_data = generate(seed).map
        structures = map_data.structures
        obstacles = {obstacle.id: obstacle for obstacle in map_data.obstacles}
        tiles = Counter(tile for structure in structures for tile in structure.tiles)
        parts = Counter(number for structure in structures for number in structure.obstacles)
        links = Counter(number for structure in structures for number in structure.links)
        floors = BattleMap(map_data).floors
        assert all(structure.name for structure in structures), seed
        assert {*tiles.values(), *parts.values(), *links.values()} <= {1}, seed
        assert {tile for tile in tiles if tile.level} == {t for t in floors if t.level}, seed
        assert {tile for tile in tiles if not tile.level} <= floors, seed
        assert parts.keys() <= obstacles.keys(), seed
        assert {n for n, found in obstacles.items() if found.kind == "parapet"} <= parts.keys()
        assert links.keys() == set(range(len(map_data.links))), seed
        # Whatever stands inside is part of the building, and nothing outside is.
        standing = {n: found.tiles for n, found in obstacles.items() if found.tiles}
        assert all((n in parts) == (at[0] in tiles) for n, at in standing.items()), seed


def test_every_place_with_a_roof_is_a_building() -> None:
    roofed = {
        place.name: any(row.strip() for row in place.roof)
        for theme in THEMES
        for place in theme.main
    }
    for seed in range(100):
        map_data = generate(seed).map
        main = max((name for name in roofed if map_data.name.startswith(name)), key=len)
        names = [structure.name for structure in map_data.structures]
        assert (main in names) == roofed[main], seed


def test_a_battle_does_not_depend_on_its_structures() -> None:
    # Some maps have no building with a roof.
    setups = [setup for setup in map(new_battle, range(10)) if setup.map.structures]
    assert len(setups) >= 5
    for setup in setups:
        bare = replace(setup, map=replace(setup.map, structures=()))
        assert play(setup).events[1:] == play(bare).events[1:], setup.seed


def test_nothing_is_parked_on_a_floor_made_like_the_street(monkeypatch: pytest.MonkeyPatch) -> None:
    ground = tuple(row.replace(INDOORS, STREET) for row in GARAGE.ground)
    garage = GARAGE._replace(ground=ground)
    monkeypatch.setattr(terrain, "THEMES", (TOWN._replace(main=(garage,), parked="9"),))
    for seed in range(20):
        map_data = generate(seed).map
        kinds = structures_of(map_data)[garage.name][1]
        assert any(obstacle.kind == "scooter" for obstacle in map_data.obstacles), seed
        assert not kinds["scooter"], seed


def test_a_ditch_covers_from_the_sides_but_not_along_it() -> None:
    marks = ["       ", "       ", " m m m ", "       ", " m m m ", "       ", "       "]
    battle_map = BattleMap(to_map("Ditch", ["...", ";;;", "..."], marks))
    crouching = Position(1, 1, 0)
    assert battle_map.cover(crouching, Position(1, 0, 0))[0] == LOW_COVER
    assert battle_map.cover(crouching, Position(1, 2, 0))[0] == LOW_COVER
    assert battle_map.cover(crouching, Position(0, 1, 0))[0] == 0


def test_streets_can_be_empty(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(terrain, "THEMES", (TOWN._replace(parked=""),))
    assert problem_with(generate(1)) is None


def test_a_broken_drawing_is_an_error_and_not_an_endless_wait(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def broken(_: terrain.Terrain) -> str:
        return "part of the map cannot be reached"

    monkeypatch.setattr(terrain, "problem_with", broken)
    with pytest.raises(RuntimeError, match="cannot be reached"):
        generate(1)
