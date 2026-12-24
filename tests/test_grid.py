from dataclasses import replace
from itertools import islice

import pytest
from hypothesis import given
from hypothesis import strategies as st

from helpers import crate, field, ground, ladder, wall
from landscapes import with_floors
from xpired.battle_map import BattleMap
from xpired.bots import play
from xpired.drawing import DEEP_SNOW, GRASS, LADDER_COST, MUD, WATER, Building, to_map
from xpired.map_data import (
    HIGH,
    HIGH_COVER,
    LOW,
    LOW_COVER,
    WEST_EDGE,
    Edge,
    MapData,
    Position,
    Tile,
)
from xpired.rules import RULES
from xpired.scenario import new_battle
from xpired.terrain import generate

STEP_COST, DIAGONAL_COST, VAULT_COST = RULES.step_cost, RULES.diagonal_cost, RULES.vault_cost


@pytest.mark.parametrize(
    ("extra", "problem"),
    [
        (Tile(3, 2, 0, GRASS, 4), r"two tiles at \(3, 2, 0\)"),
        (Tile(12, 2, 0, GRASS, 0), r"\(12, 2, 0\) is outside the map"),
        (Tile(3, -1, 0, GRASS, 0), r"\(3, -1, 0\) is outside the map"),
        (Tile(3, 2, -1, GRASS, 0), r"\(3, 2, -1\) is outside the map"),
        (Tile(3, 2, 1, "?", 8), r"\(3, 2, 1\) has the unknown terrain '\?'"),
    ],
)
def test_a_tile_that_cannot_be_there_is_an_error(extra: Tile, problem: str) -> None:
    data = field()
    with pytest.raises(ValueError, match=problem):
        BattleMap(replace(data, tiles=(*data.tiles, extra)))


def test_the_order_of_the_tiles_changes_nothing_about_a_battle() -> None:
    for seed in range(3):
        setup = new_battle(seed)
        tiles = setup.map.tiles
        backward = replace(setup, map=replace(setup.map, tiles=tiles[::-1]))
        assert play(backward).events[1:] == play(setup).events[1:]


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


def test_the_only_way_out_is_over_a_low_wall() -> None:
    def reach(way_out: str) -> dict[Position, int]:
        """List what it costs to get from the west end of two tiles between walls and water."""
        rows = ["......", f"{WATER}.....", WATER * 3 + "..."]
        blank = " " * 13
        marks = [blank, blank, "   - -       ", f"      {way_out}      ", blank, blank, blank]
        paths = BattleMap(to_map("Shut in", rows, marks)).paths
        return {tile: cost for tile, (cost, _) in paths.reach(ground(1, 1)).items()}

    inside = {ground(1, 1): 0, ground(2, 1): STEP_COST}
    assert reach("|") == inside
    over_the_wall = reach("f")
    assert over_the_wall[ground(3, 1)] == STEP_COST + VAULT_COST
    assert len(over_the_wall) == len(inside) + 6 + 3 + 3


@pytest.mark.parametrize(("walls", "straight"), [(3, True), (5, False)])
def test_the_cheapest_way_wins_and_not_the_shortest(walls: int, *, straight: bool) -> None:
    fences = [wall(x, Edge(x, 5, 0, WEST_EDGE), LOW) for x in range(3, 3 + walls)]
    start, end = ground(2, 5), ground(2 + walls, 5)
    reach = BattleMap(field(*fences)).paths.reach(start)
    rows: set[int] = set()
    tile: Position | None = end
    while tile:
        rows.add(tile.y)
        tile = reach[tile][1]
    assert (rows == {5}) == straight
    # Going around takes one more step at each end.
    around = (walls + 2) * STEP_COST
    assert reach[end][0] == (walls * VAULT_COST if straight else around)


def with_links_reversed(data: MapData) -> MapData:
    """List the links backward. A building names its links by their place in that list."""
    last = len(data.links) - 1
    buildings = (
        replace(each, links=tuple(last - number for number in each.links))
        for each in data.structures
    )
    return replace(data, links=data.links[::-1], structures=tuple(buildings))


def test_the_order_of_units_and_links_changes_nothing_about_a_battle() -> None:
    # Only with several links is there an order to change.
    several = (setup for setup in map(new_battle, range(50)) if len(setup.map.links) > 1)
    setups = list(islice(several, 2))
    assert len(setups) == 2
    for setup in setups:
        backward = replace(setup, map=with_links_reversed(setup.map), units=setup.units[::-1])
        assert play(backward).events[1:] == play(setup).events[1:]


def test_the_order_of_links_changes_nothing_about_paths_and_sight() -> None:
    data = with_floors(generate(3).map)
    assert len(data.links) > 1
    battle_map, backward = BattleMap(data), BattleMap(with_links_reversed(data))
    for link in data.links:
        for end in (link.a, link.b):
            assert battle_map.paths.reach(end) == backward.paths.reach(end)
            assert battle_map.sight.visible_from(end, 9) == backward.sight.visible_from(end, 9)
