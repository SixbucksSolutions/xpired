"""Buildings with several floors: stairs, stairwells, and what happens above and below.

Most tests use one house on open ground. From the west, its first row has a tile in front of the
stairs, the two stairs and the two tiles that they lead to on the floor above.
"""

from dataclasses import replace

import pytest

from helpers import battle, unit
from xpired.battle import has_shot
from xpired.battle_map import BattleMap
from xpired.bots import CAREFUL, HUNTER, PATIENCE, Bot, Temper, play, view_for
from xpired.drawing import GRASS, LADDER_COST, LEVEL, NOTHING, ROOF, Building, Storey, to_map
from xpired.events import (
    SIDES,
    EndTurn,
    Move,
    Overwatch,
    Shoot,
    ShotFired,
    Side,
    UnitSetup,
)
from xpired.map_data import NORTH_EDGE, WEST_EDGE, Edge, MapData, Position
from xpired.places.place import Place, draw
from xpired.weapons import SHOTGUN

# How much grass there is around the house.
YARD = 5

GROUND_FLOOR = """
+->->-+-+-+
|  U U    |
+         +
|         |
+         +
|        d|
+-+w+ +w+-+
"""
UPSTAIRS = """
+-+-+-+-+-+
|  : :    |
+         +
w        u|
+-+ +-+-+-+
|         w
+-+w+-+w+-+
"""
HOUSE = draw("House", GROUND_FLOOR, UPSTAIRS, roof=True, steep=True)
FLAT_HOUSE = draw("House", GROUND_FLOOR, UPSTAIRS, roof=True)
STAIRS_TO_THE_ROOF = draw("House", GROUND_FLOOR, roof=True)


def around(place: Place) -> MapData:
    """Put a place in the middle of an open field."""

    def spread(rows: tuple[str, ...], letter: str, scale: int = 1) -> list[str]:
        edge = letter * (scale * YARD)
        middle = [f"{edge}{row}{edge}" for row in rows]
        blank = [letter * len(middle[0])] * (scale * YARD)
        return [*blank, *middle, *blank]

    upper = [
        Storey(spread(marks, " ", 2), spread(relief, LEVEL), spread(roof, NOTHING))
        for marks, relief, roof in (map(tuple, storey) for storey in place.upper)
    ]
    ground = tuple(row.replace(" ", GRASS) for row in place.ground)
    return to_map(
        "Field",
        spread(ground, GRASS),
        spread(place.rows, " ", 2),
        [Building(place.name, spread(place.roof, NOTHING), upper)],
        spread(place.relief, LEVEL),
    )


def at(x: int, y: int, level: int = 0) -> Position:
    """Count tiles from the northwest corner of the house."""
    return Position(YARD + x, YARD + y, level)


FOOT, LOWER, UPPER, TOP = at(0, 0), at(1, 0), at(2, 0), at(3, 0, 1)


def soldier(where: Position, unit_id: int = 1, hp: int = 9) -> UnitSetup:
    return unit(unit_id, "soldiers", where, hp=hp)


def alien(where: Position, unit_id: int = 9, hp: int = 9) -> UnitSetup:
    return unit(unit_id, "aliens", where, hp=hp)


def test_stairs_cost_as_much_as_walking() -> None:
    battle_map = BattleMap(around(HOUSE))
    assert [battle_map.tiles[tile].middle for tile in (FOOT, LOWER, UPPER, TOP)] == [0, 2, 6, 8]
    for start, end in ((FOOT, TOP), (TOP, FOOT)):
        reach = battle_map.paths.reach(start)
        # Two stairs, and a step before and after them.
        assert reach[end][0] == 3 * 2
        assert reach[at(4, 0, 1)][0] == reach[at(0, 0)][0] + (8 if start == FOOT else -4)
    # Nobody gets on the upper stair from its side or from behind it, or falls down the stairwell.
    assert battle_map.paths.step_cost(at(2, 1), UPPER) is None
    assert battle_map.paths.step_cost(at(3, 0), UPPER) is None
    ways = [tile for tile, _ in battle_map.paths.neighbors(TOP)]
    assert UPPER in ways
    assert all(tile.level for tile in ways if tile != UPPER)


def test_people_see_and_shoot_through_the_stairwell_and_not_through_the_floor() -> None:
    data = around(HOUSE)
    battle_map = BattleMap(data)
    see = battle_map.sight.can_see
    assert see(FOOT, TOP)
    assert see(LOWER, at(4, 0, 1))
    assert see(UPPER, at(4, 1, 1))
    # Right below that floor, and beside the hole.
    assert not see(at(3, 0), TOP)
    assert not see(at(4, 1), TOP)
    assert not see(at(4, 1), at(4, 1, 1))
    # Whoever is below the stairwell from another side looks past the stairs.
    fight = battle(data, soldier(FOOT), alien(TOP))
    shot = next(e for e in fight.submit(Shoot(1, 9)) if isinstance(e, ShotFired))
    assert (shot.start, shot.end) == (FOOT, TOP)
    hidden = battle(data, soldier(at(4, 1)), alien(at(3, 1, 1)))
    assert not hidden.spotted["soldiers"]
    assert not hidden.spotted["aliens"]
    assert not has_shot(hidden.map, hidden.units[1].setup, at(4, 1), at(3, 1, 1))


def test_an_outer_wall_beside_a_stairwell_is_as_high_as_the_others() -> None:
    battle_map = BattleMap(around(HOUSE))
    for x in range(5):
        edge = Edge(YARD + x, YARD, 1, NORTH_EDGE)
        assert (battle_map.surface_at(edge), battle_map.edge_height(edge)) == (8, 8), x
    # The only way to look out is through the windows, and the stairwell is not one.
    outside = at(1, -4)
    assert not any(battle_map.sight.can_see(at(x, 1, 1), outside) for x in range(5))
    assert battle_map.sight.can_see(at(0, 1, 1), at(-3, 1))
    (building,) = battle_map.structures.values()
    beside_the_hole = battle_map.barriers[Edge(YARD + 1, YARD, 1, NORTH_EDGE)].owners
    assert set(beside_the_hole) <= set(building.obstacles)


def test_stairs_on_the_top_floor_lead_to_the_roof() -> None:
    battle_map = BattleMap(around(STAIRS_TO_THE_ROOF))
    assert battle_map.paths.reach(FOOT)[TOP][0] == 6
    # A low wall runs around the hole, except where the stairs come up.
    around_it = {
        edge
        for obstacle in battle_map.obstacles.values()
        if obstacle.kind == "parapet"
        for edge in battle_map.edges_of[obstacle.id]
    }
    assert Edge(YARD + 1, YARD, 1, WEST_EDGE) in around_it
    assert Edge(YARD + 2, YARD + 1, 1, NORTH_EDGE) in around_it
    assert Edge(YARD + 3, YARD, 1, WEST_EDGE) not in around_it


@pytest.mark.parametrize("storeys", [1, 2, 3])
def test_a_ladder_costs_more_the_more_storeys_it_climbs(storeys: int) -> None:
    letters = [*"_" * (storeys - 1), ROOF]
    roof, *others = ([NOTHING * 2, letter + NOTHING] for letter in letters)
    blank = [" " * 5] * 5
    upper = [Storey(blank, [LEVEL * 2] * 2, other) for other in others]
    marks = [blank[0], " L   ", *blank[2:]]
    data = to_map("Hut", [GRASS * 2] * 2, marks, [Building("Hut", roof, upper)])
    (ladder,) = data.links
    assert ladder.b == Position(0, 1, storeys)
    assert ladder.cost == LADDER_COST * storeys


@pytest.mark.parametrize("temper", [CAREFUL, HUNTER])
@pytest.mark.parametrize("hiding", [at(0, 2, 1), at(4, 0, 1), at(4, 2, 1), at(4, 2, 2)])
def test_a_bot_finds_the_last_enemy_upstairs(temper: Temper, hiding: Position) -> None:
    place = STAIRS_UP_AND_UP if hiding.level == 2 else HOUSE
    squad = [soldier(at(x, 7), number) for number, x in enumerate((0, 2, 4), start=1)]
    fight = battle(around(place), *squad, alien(hiding, hp=4), max_turns=20)
    bot = Bot(fight.setup, "soldiers", temper)
    while not fight.ended:
        if fight.active == "soldiers":
            bot.give_order(fight)
        else:
            fight.submit(EndTurn())
    assert fight.ended.winner == "soldiers"


STAIRS_UP_AND_UP = draw(
    "House",
    GROUND_FLOOR,
    """
+-+-+-+-+-+
|  : :    |
+         +
w         |
+   < <   +
|   U U   w
+-+w+-+w+-+
""",
    """
+-+-+-+-+-+
|         |
+         +
w         |
+         +
|   : :   w
+-+w+-+w+-+
""",
    roof=True,
)


@pytest.mark.parametrize("first", SIDES)
@pytest.mark.parametrize("seed", range(6))
def test_two_squads_fight_over_a_stairwell_until_one_wins(first: Side, seed: int) -> None:
    below = [at(4, 1), at(1, 2), at(0, 1)]
    above = [at(4, 0, 1), at(3, 1, 1), at(4, 2, 1)]
    lower: Side = first
    upper: Side = "aliens" if first == "soldiers" else "soldiers"
    units = [
        *(unit(number, lower, where, hp=4) for number, where in enumerate(below, start=1)),
        *(unit(number, upper, where, hp=4) for number, where in enumerate(above, start=5)),
    ]
    setup = battle(around(HOUSE), *units, seed=seed, max_turns=20).setup
    fight = play(setup)
    assert fight.ended is not None
    assert fight.ended.winner is not None


def test_one_soldier_on_each_floor_do_not_wait_for_each_other() -> None:
    for seed in range(10):
        setup = battle(
            around(HOUSE),
            replace(soldier(at(4, 1), hp=5), weapon=SHOTGUN, grenades=()),
            replace(alien(at(4, 0, 1), hp=5), grenades=()),
            seed=seed,
            max_turns=20,
        ).setup
        fight = play(setup)
        assert fight.ended is not None
        assert fight.ended.winner is not None, seed


def test_a_long_wait_for_a_good_shot_ends() -> None:
    """Two units that see each other, and have no good shot, do not wait until time runs out."""
    fight = battle(around(HOUSE), soldier(at(-5, -5)), alien(at(3, -5)))
    bot = Bot(fight.setup, "soldiers", replace(CAREFUL, lowest_shot=101, move_gain=1000))
    view = view_for(fight, "soldiers")
    assert view.enemies
    order, _ = bot.next_order(replace(view, turn=PATIENCE))
    assert isinstance(order, Overwatch)
    order, _ = bot.next_order(replace(view, turn=PATIENCE + 1))
    assert isinstance(order, Move)
    assert order.path[-1].x > at(-5, -5).x
