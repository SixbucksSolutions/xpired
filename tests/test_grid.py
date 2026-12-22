from dataclasses import replace

import pytest
from hypothesis import given
from hypothesis import strategies as st

from helpers import crate, field, ground, ladder, wall
from xpired.battle_map import BattleMap
from xpired.drawing import DEEP_SNOW, LADDER_COST, MUD, Building, to_map
from xpired.map_data import (
    HIGH,
    HIGH_COVER,
    LOW,
    LOW_COVER,
    NORTH_EDGE,
    WEST_EDGE,
    Edge,
    Position,
    distance_squared,
)
from xpired.paths import DIAGONAL_COST, STEP_COST, VAULT_COST
from xpired.terrain import generate

SIZE = 7
tiles = st.builds(Position, st.integers(0, SIZE - 1), st.integers(0, SIZE - 1), st.integers(0, 1))
edges = st.builds(
    Edge,
    st.integers(0, SIZE),
    st.integers(0, SIZE),
    st.integers(0, 1),
    st.sampled_from([WEST_EDGE, NORTH_EDGE]),
)
walls = st.lists(st.tuples(edges, st.sampled_from([LOW, HIGH])), max_size=30)
roofs = st.sets(st.tuples(st.integers(0, SIZE - 1), st.integers(0, SIZE - 1)))


def test_open_ground_is_visible_in_every_direction() -> None:
    open_field = BattleMap(field())
    assert all(open_field.sight.can_see(ground(5, 5), tile) for tile in open_field.floors)


def test_high_wall_blocks_sight_and_low_wall_does_not() -> None:
    row = [Edge(5, y, 0, WEST_EDGE) for y in range(12)]
    high = BattleMap(field(*(wall(i, edge, HIGH) for i, edge in enumerate(row))))
    low = BattleMap(field(*(wall(i, edge, LOW) for i, edge in enumerate(row))))
    assert not high.sight.can_see(ground(2, 5), ground(8, 5))
    assert low.sight.can_see(ground(2, 5), ground(8, 5))


def test_unit_can_lean_around_the_end_of_a_high_wall() -> None:
    battle_map = BattleMap(field(crate(1, 5, 5, HIGH)))
    assert battle_map.sight.can_see(ground(4, 5), ground(9, 5))
    assert not battle_map.sight.can_see(ground(3, 5), ground(9, 5))
    line = battle_map.sight.sight_line(ground(4, 5), ground(9, 5))
    assert line is not None
    assert line == (ground(4, 4), ground(9, 5)) or line == (ground(4, 6), ground(9, 5))
    assert battle_map.sight.sight_line(ground(9, 5), ground(4, 5)) == (line[1], line[0])


def test_floor_above_blocks_sight() -> None:
    roof = tuple(Position(x, y, 1) for x in range(4, 8) for y in range(4, 8))
    battle_map = BattleMap(field(roof=roof))
    assert not battle_map.sight.can_see(ground(5, 5), Position(5, 5, 1))
    assert battle_map.sight.can_see(ground(0, 5), Position(4, 5, 1))


@given(walls, roofs, tiles, tiles)
def test_sight_is_mutual(
    wall_list: list[tuple[Edge, int]], roof: set[tuple[int, int]], a: Position, b: Position
) -> None:
    obstacles = [wall(i, edge, height) for i, (edge, height) in enumerate(wall_list)]
    upstairs = tuple(Position(x, y, 1) for x, y in sorted(roof))
    data = field(*obstacles, width=SIZE, height=SIZE, roof=upstairs)
    # A new map for each direction, so a remembered answer cannot hide a difference.
    assert BattleMap(data).sight.can_see(a, b) == BattleMap(data).sight.can_see(b, a)


def test_steps_have_different_costs() -> None:
    battle_map = BattleMap(field(wall(1, Edge(6, 5, 0, WEST_EDGE), LOW)))
    assert battle_map.paths.step_cost(ground(5, 5), ground(4, 5)) == STEP_COST
    assert battle_map.paths.step_cost(ground(5, 5), ground(4, 4)) == DIAGONAL_COST
    assert battle_map.paths.step_cost(ground(5, 5), ground(6, 5)) == VAULT_COST
    assert battle_map.paths.step_cost(ground(5, 5), ground(7, 5)) is None


def test_slow_ground_costs_extra_both_ways() -> None:
    marks = [" " * 9, " " * 9, " " * 9, " L       ", " " * 9, " " * 9, " " * 9]
    marks[1] = "    s    "
    ground_rows = [f".{MUD}{DEEP_SNOW}.", f"{MUD}_..", "...."]
    shed = Building("Shed", ["    ", " ^  ", "    "])
    paths = BattleMap(to_map("Bog", ground_rows, marks, [shed])).paths
    steps = {
        (ground(2, 0), ground(3, 0)): STEP_COST + 1,
        # The harder of the two tiles counts, and not both.
        (ground(1, 0), ground(2, 0)): VAULT_COST + 1,
        (ground(3, 1), ground(2, 0)): DIAGONAL_COST + 1,
        (ground(0, 1), Position(1, 1, 1)): LADDER_COST + 1,
        (ground(2, 1), ground(3, 1)): STEP_COST,
    }
    for (a, b), cost in steps.items():
        assert paths.step_cost(a, b) == paths.step_cost(b, a) == cost


def test_water_can_be_seen_but_not_entered() -> None:
    battle_map = BattleMap(to_map("Pond", [".~~."] * 3, [" " * 9] * 7))
    pond = ground(1, 1)
    assert pond in battle_map.sight.visible_from(ground(0, 1), 3)
    assert ground(3, 1) in battle_map.sight.visible_from(ground(0, 1), 3)
    assert not battle_map.standable(pond)
    assert battle_map.paths.step_cost(ground(0, 1), pond) is None
    assert ground(3, 1) not in battle_map.paths.reach(ground(0, 1))


def test_nobody_cuts_the_corner_of_an_obstacle() -> None:
    battle_map = BattleMap(field(crate(1, 5, 5, LOW)))
    assert battle_map.paths.step_cost(ground(4, 5), ground(5, 4)) is None
    assert battle_map.paths.step_cost(ground(4, 5), ground(5, 5)) is None


def test_ladder_connects_levels() -> None:
    top = Position(5, 5, 1)
    battle_map = BattleMap(field(roof=(top,), links=(ladder(ground(4, 5), top),)))
    assert top in battle_map.paths.reach(ground(4, 5))
    assert ground(4, 5) in battle_map.paths.reach(top)


@given(st.integers(0, 50), st.data())
def test_movement_costs_the_same_both_ways(seed: int, data: st.DataObject) -> None:
    battle_map = BattleMap(generate(seed).map)
    open_tiles = st.sampled_from(sorted(battle_map.floors - battle_map.blocked))
    a, b = data.draw(open_tiles), data.draw(open_tiles)
    assert battle_map.paths.reach(a)[b][0] == battle_map.paths.reach(b)[a][0]


def test_cover_depends_on_where_the_attacker_is() -> None:
    battle_map = BattleMap(field(wall(1, Edge(5, 5, 0, WEST_EDGE), LOW)))
    assert battle_map.cover(ground(5, 5), ground(1, 5)) == (LOW_COVER, 1)
    assert battle_map.cover(ground(5, 5), ground(9, 5)) == (0, None)
    assert battle_map.cover(ground(5, 5), ground(5, 1)) == (0, None)


@pytest.mark.parametrize("first", [1, 2])
def test_a_shot_reaches_what_stands_beside_a_wall_before_the_wall(first: int) -> None:
    edge = Edge(5, 5, 0, WEST_EDGE)
    shelves, plank = crate(first, 4, 5, HIGH), wall(3 - first, edge, HIGH)
    for obstacles in ((shelves, plank), (plank, shelves)):
        battle_map = BattleMap(field(*obstacles))
        assert battle_map.cover(ground(5, 5), ground(1, 5)) == (HIGH_COVER, first)
    # Whatever protects better still counts, wherever it stands.
    battle_map = BattleMap(field(crate(first, 4, 5, LOW), plank))
    assert battle_map.cover(ground(5, 5), ground(1, 5)) == (HIGH_COVER, 3 - first)


def test_destroying_a_wall_opens_sight_and_movement() -> None:
    row = [wall(i, Edge(5, i, 0, WEST_EDGE), HIGH, hp=4) for i in range(12)]
    battle_map = BattleMap(field(*row))
    assert battle_map.damage(5, 3) == 1
    assert not battle_map.sight.can_see(ground(2, 5), ground(8, 5))
    assert battle_map.damage(5, 3) == 0
    assert battle_map.sight.can_see(ground(2, 5), ground(8, 5))
    assert battle_map.paths.step_cost(ground(4, 5), ground(5, 5)) == STEP_COST


@given(walls, roofs, st.lists(st.integers(0, 29), max_size=8, unique=True))
def test_remembered_sight_is_right_after_walls_are_destroyed(
    placed: list[tuple[Edge, int]], roof: set[tuple[int, int]], targets: list[int]
) -> None:
    obstacles = [wall(i, edge, height, hp=1) for i, (edge, height) in enumerate(placed)]
    data = field(
        *obstacles,
        width=SIZE,
        height=SIZE,
        roof=tuple(Position(x, y, 1) for x, y in sorted(roof)),
    )
    worn = BattleMap(data)
    corners = [ground(x, y) for x in (0, 3, 6) for y in (0, 3, 6)]
    for target in [t for t in targets if t < len(placed)]:
        # Ask first, so that there are old answers to get wrong.
        for corner in corners:
            worn.sight.visible_from(corner, SIZE)
        worn.damage(target, 1)
    left = [o for o in obstacles if o.id in worn.obstacles]
    fresh = BattleMap(replace(data, obstacles=tuple(left)))
    for corner in corners:
        assert worn.sight.visible_from(corner, SIZE) == fresh.sight.visible_from(corner, SIZE)
        for tile in fresh.floors:
            assert worn.sight.sight_line(corner, tile) == fresh.sight.sight_line(corner, tile)


@pytest.mark.parametrize("seed", range(4))
def test_everything_in_view_has_a_line_of_sight(seed: int) -> None:
    # What a unit sees and who can shoot whom are worked out in two different ways.
    battle_map = BattleMap(generate(seed).map)
    for destroyed in (0, 20):
        for obstacle in list(battle_map.obstacles)[:destroyed]:
            battle_map.damage(obstacle, 99)
        for tile in sorted(battle_map.floors)[:: 60 + seed]:
            near = [other for other in battle_map.tiles if distance_squared(tile, other) <= 81]
            lines = {other for other in near if battle_map.sight.can_see(tile, other)}
            assert battle_map.sight.visible_from(tile, 9) == lines
