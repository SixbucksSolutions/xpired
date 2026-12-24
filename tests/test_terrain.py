from collections import Counter
from collections.abc import Iterable
from dataclasses import replace

import pytest
from hypothesis import given
from hypothesis import strategies as st

from helpers import battle, ground, ladder, unit
from twins import without_rust
from xpired import terrain
from xpired.battle import Battle, blast_tiles
from xpired.battle_map import BattleMap
from xpired.bots import play
from xpired.dice import MAX_SEED
from xpired.drawing import (
    COBBLES,
    INDOORS,
    JOINT,
    STREET,
    WATER,
    WAYS,
    Building,
    to_map,
    turn,
)
from xpired.events import BuildingWeakened, EndTurn, ObstacleDamaged, Shoot, ShotFired, ThrowGrenade
from xpired.map_data import (
    LOW,
    LOW_COVER,
    NORTH_EDGE,
    POOR_COVER,
    WEST_EDGE,
    Edge,
    MapData,
    Position,
)
from xpired.places.public import FIRE_STATION as GARAGE
from xpired.scenario import new_battle
from xpired.terrain import generate, problem_with
from xpired.themes import THEMES, TOWN
from xpired.weapons import FRAG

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


def test_the_tiles_of_a_map_are_in_order() -> None:
    for seed in range(20):
        order = [(tile.level, tile.y, tile.x) for tile in generate(seed).map.tiles]
        assert order == sorted(set(order)), seed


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
    buildings = [Building(each.name, turn(each.roof, way)) for each in (stable, house)]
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
        above = {tile.position for tile in map_data.tiles if tile.level}
        assert all(structure.name for structure in structures), seed
        assert {*tiles.values(), *parts.values(), *links.values()} <= {1}, seed
        assert {tile for tile in tiles if tile.level} == above, seed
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


def test_a_battle_without_a_collapse_does_not_depend_on_its_structures() -> None:
    # Some maps have no building with a roof.
    setups = [setup for setup in map(new_battle, range(10)) if setup.map.structures]
    assert len(setups) >= 5
    for setup in setups:
        bare = replace(setup, map=replace(setup.map, structures=()))
        events = play(setup).events
        assert not any(isinstance(event, BuildingWeakened) for event in events)
        assert events[1:] == play(bare).events[1:], setup.seed


def test_nothing_is_parked_on_a_floor_made_like_the_street(monkeypatch: pytest.MonkeyPatch) -> None:
    ground = tuple(row.replace(INDOORS, STREET) for row in GARAGE.ground)
    garage = GARAGE._replace(ground=ground)
    monkeypatch.setattr(terrain, "THEMES", (TOWN._replace(main=(garage,), parked="9"),))
    for seed in range(20):
        map_data = generate(seed).map
        kinds = structures_of(map_data)[garage.name][1]
        assert any(obstacle.kind == "scooter" for obstacle in map_data.obstacles), seed
        assert not kinds["scooter"], seed


@pytest.mark.parametrize("bars", "*]")
def test_people_see_through_a_tall_fence_that_nobody_can_cross(bars: str) -> None:
    blank = " " * 11
    # The fence runs from top to bottom, between the third and the fourth column.
    marks = [blank if row % 2 == 0 else f"      {bars}    " for row in range(11)]
    battle_map = BattleMap(to_map("Fence", ["....."] * 5, marks))
    here, there = Position(2, 2, 0), Position(3, 2, 0)
    assert battle_map.cover(here, there)[0] == POOR_COVER
    assert battle_map.cover_around(there) == (0, 0, 0, POOR_COVER)
    assert set(battle_map.paths.reach(here)) == {
        Position(x, y, 0) for x in range(3) for y in range(5)
    }
    for tile in battle_map.floors:
        # Nobody leans out beside it, because nobody has to.
        assert battle_map.sight.sight_points(tile) == (tile,)
        assert battle_map.sight.visible_from(tile, 9) == battle_map.floors
        assert battle_map.sight.sight_line(here, tile) == (here, tile)


@pytest.mark.parametrize("bars", "*]")
def test_nobody_leans_through_a_tall_fence(bars: str) -> None:
    blank = " " * 7
    # The wall is to the right of the middle tile. The fence closes it off above and below.
    marks = [blank, blank, f"   {bars}   ", "    |  ", f"   {bars}   ", blank, blank]
    middle = Position(1, 1, 0)
    fenced = BattleMap(to_map("Fenced", ["..."] * 3, marks))
    assert fenced.sight.sight_points(middle) == (middle,)
    opened = BattleMap(to_map("Open", ["..."] * 3, [row.replace(bars, " ") for row in marks]))
    assert len(opened.sight.sight_points(middle)) == 3


def test_two_squads_can_shoot_each_other_through_a_wire_fence() -> None:
    blank = " " * 25
    marks = [blank if row % 2 == 0 else f"{'*':>13}{' ' * 12}" for row in range(25)]
    data = to_map("Fence", ["." * 12] * 12, marks)
    soldier = unit(1, "soldiers", Position(3, 5, 0), hp=99)
    fight = battle(data, soldier, unit(2, "aliens", Position(6, 5, 0), hp=99))
    fired = [*fight.submit(Shoot(1, 2)), *fight.submit(EndTurn()), *fight.submit(Shoot(2, 1))]
    shots = [event for event in fired if isinstance(event, ShotFired)]
    assert [(shot.unit, shot.cover) for shot in shots] == [(1, POOR_COVER), (2, 0)]
    assert all(shot.flanked for shot in shots)


def test_a_ditch_covers_from_the_sides_but_not_along_it() -> None:
    relief = ["+++", "---", "+++"]
    battle_map = BattleMap(to_map("Ditch", ["...", ";;;", "..."], [" " * 7] * 7, relief=relief))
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


# Drawings of one thing on several tiles, with how many outer sides it has.
SHAPES = [
    (["B"], 4),
    (["B.B.B"], 8),
    (["B.B", ". .", "B.B"], 8),
    (["B  ", ".  ", "B.B"], 8),
    (["B   B", ".   .", "B.B.B"], 12),
    (["B.B.B", ".   .", "B   B", ".   .", "B.B.B"], 16),
    (["  B  ", "  .  ", "B.B.B", "  .  ", "  B  "], 12),
]


def _yard(shape: list[str], letter: str) -> list[str]:
    """Draw a shape in the middle of a field of seven by seven tiles."""
    marks = [" " * 15 for _ in range(15)]
    for row, line in enumerate(shape, start=5):
        marks[row] = f"     {line}".ljust(15).replace("B", letter)
    return marks


@pytest.mark.parametrize(("shape", "sides"), SHAPES)
@pytest.mark.parametrize("letter", "cC")
def test_a_joined_shape_plays_like_its_tiles_side_by_side(
    shape: list[str], sides: int, letter: str
) -> None:
    ground, marks = ["." * 7] * 7, _yard(shape, letter)
    one = BattleMap(to_map("One", ground, marks))
    many = BattleMap(to_map("Many", ground, [row.replace(JOINT, " ") for row in marks]))
    assert len(one.obstacles) == 1
    assert len(one.edges_of[1]) == len(set(one.edges_of[1])) == sides
    assert len(many.obstacles) == len(one.blocked) == "".join(shape).count("B")
    assert one.blocked == many.blocked
    open_tiles = sorted(one.floors - one.blocked)
    for tile in open_tiles:
        assert one.paths.neighbors(tile) == many.paths.neighbors(tile)
        assert one.cover_around(tile) == many.cover_around(tile)
        for other in open_tiles:
            assert one.sight.sight_line(tile, other) == many.sight.sight_line(tile, other)
            assert one.cover(tile, other)[0] == many.cover(tile, other)[0]


@pytest.mark.parametrize("way", range(WAYS))
def test_joints_survive_turning(way: int) -> None:
    marks = _yard(["B  ", ".  ", "B.B", "   ", "B B"], "c")
    turned = to_map("Turned", ["." * 7] * 7, turn(marks, way))
    assert sorted(len(thing.tiles) for thing in turned.obstacles) == [1, 1, 3]


def test_a_joined_thing_gets_its_number_at_its_first_tile() -> None:
    marks = _yard(["b B b", "  .  ", "B.B b"], "c")
    things = to_map("Order", ["." * 7] * 7, marks).obstacles
    assert [(thing.id, thing.kind, len(thing.tiles)) for thing in things] == [
        (1, "bush", 1),
        (2, "crate", 3),
        (3, "bush", 1),
        (4, "bush", 1),
    ]
    assert things[1].tiles == (Position(3, 2, 0), Position(2, 3, 0), Position(3, 3, 0))


@pytest.mark.parametrize(
    "marks",
    [
        ["     ", " c.b ", "     "],
        ["     ", " c.  ", "     "],
        ["     ", "  .  ", "     "],
        ["     ", ".c   ", "     "],
        [" .   ", " c   ", "     "],
        ["     ", " c   ", " .   "],
    ],
)
def test_a_joint_between_different_things_is_an_error(marks: list[str]) -> None:
    with pytest.raises(ValueError, match="does not join one thing"):
        to_map("Wrong", [".."], marks)


def test_a_grenade_damages_a_big_thing_once_and_it_disappears_all_at_once() -> None:
    data = to_map("Bus", ["." * 7] * 7, _yard(["=.=.="], "c"))
    fight = battle(
        data, unit(1, "soldiers", Position(3, 5, 0), hp=99), unit(2, "aliens", Position(0, 0, 0))
    )
    expected = [ObstacleDamaged(1, 8, 4), ObstacleDamaged(1, 8, 0)]
    for damaged in expected:
        assert fight.map.blocked == {Position(x, 2, 0) for x in (2, 3, 4)}
        events = fight.submit(ThrowGrenade(1, Position(3, 3, 0)))
        assert [e for e in events if isinstance(e, ObstacleDamaged)] == [damaged]
        without_rust(fight)
        fight.units[1].grenades = (FRAG,)
        fight.submit(EndTurn())
        fight.submit(EndTurn())
    assert not fight.map.blocked
    assert not fight.map.barriers


@pytest.mark.parametrize("way", range(1, WAYS))
def test_turning_a_map_changes_nothing_at_its_edge(way: int) -> None:
    rows = ["......", "......", "......", "......", "....~."]
    marks = [
        "             ",
        "  |     |    ",
        "         f   ",
        "             ",
        "             ",
        "  -|         ",
        "             ",
        "       C     ",
        " -           ",
        "            |",
        "     -       ",
    ]
    # Give every tile its own letter, to find out where it is after the turn.
    letters = ["ABCDEF", "GHIJKL", "MNOPQR", "STUVWX", "abcdef"]
    places = {letter: ground(x, y) for y, row in enumerate(letters) for x, letter in enumerate(row)}
    turned_places = {
        places[letter]: ground(x, y)
        for y, row in enumerate(turn(letters, way))
        for x, letter in enumerate(row)
    }
    plain = BattleMap(to_map("Plain", rows, marks))
    turned = BattleMap(to_map("Turned", turn(rows, way), turn(marks, way)))

    def after(tiles: Iterable[Position]) -> set[Position]:
        return {turned_places[tile] for tile in tiles}

    edge = [at for at in sorted(plain.floors) if at.x in (0, 5) or at.y in (0, 4)]
    assert any(len(plain.sight.sight_points(at)) > 1 for at in edge)
    for at in edge:
        to = turned_places[at]
        assert after(plain.sight.visible_from(at, 9)) == turned.sight.visible_from(to, 9)
        assert after(plain.sight.sight_points(at)) == set(turned.sight.sight_points(to))
        assert after(blast_tiles(plain, at, 4)) == blast_tiles(turned, to, 4)
        steps = {(turned_places[tile], cost) for tile, cost in plain.paths.neighbors(at)}
        assert steps == set(turned.paths.neighbors(to))
        for attacker in plain.floors:
            cover, _ = plain.cover(at, attacker)
            assert cover == turned.cover(to, turned_places[attacker])[0]
