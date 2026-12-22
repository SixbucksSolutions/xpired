from hypothesis import given
from hypothesis import strategies as st

from helpers import crate, field, ground, ladder, wall
from xpired.battle_map import BattleMap
from xpired.map_data import (
    HIGH,
    LOW,
    LOW_COVER,
    WEST_EDGE,
    Edge,
    Position,
)
from xpired.paths import DIAGONAL_COST, STEP_COST, VAULT_COST
from xpired.terrain import generate


def test_steps_have_different_costs() -> None:
    battle_map = BattleMap(field(wall(1, Edge(6, 5, 0, WEST_EDGE), LOW)))
    assert battle_map.paths.step_cost(ground(5, 5), ground(4, 5)) == STEP_COST
    assert battle_map.paths.step_cost(ground(5, 5), ground(4, 4)) == DIAGONAL_COST
    assert battle_map.paths.step_cost(ground(5, 5), ground(6, 5)) == VAULT_COST
    assert battle_map.paths.step_cost(ground(5, 5), ground(7, 5)) is None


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


def test_destroying_a_wall_opens_sight_and_movement() -> None:
    row = [wall(i, Edge(5, i, 0, WEST_EDGE), HIGH, hp=4) for i in range(12)]
    battle_map = BattleMap(field(*row))
    assert battle_map.damage(5, 3) == 1
    assert not battle_map.sight.can_see(ground(2, 5), ground(8, 5))
    assert battle_map.damage(5, 3) == 0
    assert battle_map.sight.can_see(ground(2, 5), ground(8, 5))
    assert battle_map.paths.step_cost(ground(4, 5), ground(5, 5)) == STEP_COST
