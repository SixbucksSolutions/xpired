from dataclasses import replace

import pytest

from helpers import battle, field, ground, pane, unit, wall
from xpired.battle import IllegalOrderError, has_shot
from xpired.battle_map import BattleMap
from xpired.events import (
    EndTurn,
    Event,
    Grenade,
    Move,
    ObstacleDamaged,
    Reload,
    Shoot,
    ShotFired,
    ThrowGrenade,
    UnitDamaged,
    UnitKilled,
    UnitLost,
    UnitMoved,
    UnitSetup,
    UnitSpotted,
    Weapon,
)
from xpired.games import choices_for
from xpired.map_data import (
    HIGH,
    LOW,
    LOW_COVER,
    NORTH_EDGE,
    UNBREAKABLE,
    WEST_EDGE,
    Edge,
    ObstacleData,
    Position,
    Structure,
)
from xpired.weapons import RIFLE, SNIPER_RIFLE


def soldier(x: int, y: int, unit_id: int = 1, weapon: Weapon = RIFLE, **changes: int) -> UnitSetup:
    return unit(unit_id, "soldiers", ground(x, y), weapon, **changes)


def alien(x: int, y: int, unit_id: int = 2, weapon: Weapon = RIFLE, **changes: int) -> UnitSetup:
    return unit(unit_id, "aliens", ground(x, y), weapon, **changes)


def shots(events: list[Event]) -> list[ShotFired]:
    return [event for event in events if isinstance(event, ShotFired)]


def test_reload_uses_one_action_and_fills_the_clip() -> None:
    fight = battle(field(), soldier(2, 5, weapon=replace(RIFLE, clip=1)), alien(8, 5, hp=99))
    with pytest.raises(IllegalOrderError, match="already loaded"):
        fight.submit(Reload(1))
    fight.submit(Shoot(1, 2))
    fight.submit(EndTurn())
    fight.submit(EndTurn())
    with pytest.raises(IllegalOrderError, match="out of ammunition"):
        fight.submit(Shoot(1, 2))
    fight.submit(Reload(1))
    fight.submit(Shoot(1, 2))


def test_walking_into_view_spots_the_enemy() -> None:
    fight = battle(field(), soldier(0, 5, sight=5), alien(7, 5, sight=5))
    events = fight.submit(Move(1, (ground(1, 5), ground(2, 5))))
    second_step = events.index(UnitMoved(1, ground(2, 5)))
    assert events.index(UnitSpotted("soldiers", 2)) > second_step


def test_battle_ends_when_one_side_is_gone() -> None:
    fight = battle(field(), soldier(5, 5, aim=200), alien(6, 5, hp=1))
    for _ in range(5):
        if fight.ended:
            break
        fight.submit(Shoot(1, 2))
        if not fight.ended:
            fight.submit(EndTurn())
            fight.submit(EndTurn())
    assert fight.ended
    assert fight.ended.winner == "soldiers"
    with pytest.raises(IllegalOrderError, match="over"):
        fight.submit(EndTurn())


def test_battle_ends_without_a_winner_at_the_turn_limit() -> None:
    fight = battle(field(), soldier(0, 0), alien(11, 11), max_turns=2)
    for _ in range(4):
        fight.submit(EndTurn())
    assert fight.ended
    assert fight.ended.winner is None
    assert fight.ended.reason == "turn_limit"


def carrying(setup: UnitSetup, *grenades: Grenade) -> UnitSetup:
    return replace(setup, grenades=grenades)


def damaged(events: list[Event]) -> list[ObstacleDamaged]:
    return [event for event in events if isinstance(event, ObstacleDamaged)]


def glass_row(x: int, first_id: int = 1) -> list[ObstacleData]:
    """Put a glass wall across the whole map, on the west edge of a column."""
    return [pane(first_id + y, Edge(x, y, 0, WEST_EDGE)) for y in range(12)]


def test_sight_and_paths_know_at_once_that_glass_is_gone() -> None:
    # A unit at 4, 5 can lean north past the end of the high wall once no glass is in the way.
    data = field(
        wall(1, Edge(5, 5, 0, WEST_EDGE), HIGH),
        pane(2, Edge(4, 5, 0, NORTH_EDGE)),
        pane(3, Edge(4, 6, 0, NORTH_EDGE)),
    )
    battle_map = BattleMap(data)
    here = ground(4, 5)
    assert battle_map.sight.sight_points(here) == (here,)
    assert ground(9, 5) not in battle_map.sight.visible_from(here, 9)
    assert battle_map.paths.step_cost(here, ground(4, 4)) is None
    battle_map.damage(2, 1)
    assert battle_map.sight.sight_points(here) == (here, ground(4, 4))
    assert ground(9, 5) in battle_map.sight.visible_from(here, 9)
    assert battle_map.paths.step_cost(here, ground(4, 4)) == 2


def test_what_only_a_dead_soldier_saw_is_out_of_view_at_once() -> None:
    fight = battle(
        field(width=24),
        soldier(0, 5, weapon=SNIPER_RIFLE, sight=5),
        soldier(10, 5, 3, hp=3),
        alien(15, 5),
    )
    assert fight.can_target(fight.units[1], fight.units[2])
    fight.submit(EndTurn())
    events = fight.submit(ThrowGrenade(2, ground(10, 5)))
    assert UnitKilled(3, 2) in events
    assert UnitLost("soldiers", 2) in events
    assert fight.sight["soldiers"] == fight.map.sight.visible_from(ground(0, 5), 5)
    assert fight.last_known["soldiers"] == {2: ground(15, 5)}
    fight.submit(EndTurn())
    with pytest.raises(IllegalOrderError, match="no shot"):
        fight.submit(Shoot(1, 2))


def test_somebody_can_walk_over_the_dead_in_a_gap() -> None:
    walls = [
        wall(y + 1, Edge(5, y, 0, WEST_EDGE), HIGH, toughness=UNBREAKABLE)
        for y in range(12)
        if y != 5
    ]
    fight = battle(
        field(*walls), soldier(2, 4), soldier(2, 5, 3), alien(5, 5, hp=3), alien(11, 11, 4)
    )
    assert UnitKilled(2, 1) in fight.submit(ThrowGrenade(1, ground(5, 5)))
    fight.submit(Move(3, tuple(ground(x, 5) for x in range(3, 7))))
    assert fight.units[3].position == ground(6, 5)


@pytest.mark.parametrize("hp", [5, 3])
def test_a_side_does_not_learn_that_its_grenade_hurt_somebody_unseen(hp: int) -> None:
    # The grenade explodes right past the end of a wall, where nobody sees who is around the corner.
    walls = [wall(y + 1, Edge(6, y, 0, WEST_EDGE), HIGH, 0, UNBREAKABLE) for y in range(5)]

    def learned(hidden: Position) -> tuple[int, list[Event]]:
        others = alien(*hidden[:2], hp=hp), alien(11, 0, 3)
        fight = battle(field(*walls), soldier(2, 3), *others)
        fight.submit(ThrowGrenade(1, ground(6, 5)))
        return fight.units[2].hp, fight.known["soldiers"]

    (hurt, after_a_hit), (unhurt, after_a_miss) = learned(ground(7, 4)), learned(ground(11, 11))
    assert (hurt, unhurt) == (hp - 3, hp)
    assert after_a_hit == after_a_miss


def test_an_alien_uncovered_by_a_grenade_that_kills_the_only_witness_is_not_in_view() -> None:
    walls = [wall(y + 1, Edge(5, y, 0, WEST_EDGE), HIGH) for y in range(12)]
    sniper = soldier(0, 5, 3, SNIPER_RIFLE, sight=2)
    fight = battle(field(*walls), soldier(3, 5, hp=3), sniper, alien(8, 5))
    events = fight.submit(ThrowGrenade(1, ground(4, 5)))
    seen, killed = events.index(UnitSpotted("soldiers", 2)), events.index(UnitKilled(1, 1))
    assert seen < killed < events.index(UnitLost("soldiers", 2))
    assert not fight.spotted["soldiers"]
    # The sniper has a clear line through the hole, but nobody tells it where to aim.
    assert has_shot(fight.map, sniper, ground(0, 5), ground(8, 5))
    with pytest.raises(IllegalOrderError, match="no shot"):
        fight.submit(Shoot(3, 2))


@pytest.mark.parametrize(
    ("x", "y"), [(0, 0), (3, 0), (5, 0), (0, 3), (5, 3), (0, 5), (3, 5), (5, 5)]
)
def test_the_edge_of_the_map_is_a_place_like_any_other(x: int, y: int) -> None:
    around = [
        edge
        for at in range(6)
        for edge in (
            Edge(at, 0, 0, NORTH_EDGE),
            Edge(at, 6, 0, NORTH_EDGE),
            Edge(0, at, 0, WEST_EDGE),
            Edge(6, at, 0, WEST_EDGE),
        )
    ]
    fence = (wall(number, edge, LOW) for number, edge in enumerate(around, start=1))
    walker = soldier(x, y, hp=99, speed=30)
    fight = battle(field(*fence, width=6, height=6), walker, alien(2, 2, hp=99))
    here, tiles = ground(x, y), set(fight.map.tiles)
    beside = [ground(x, y - 1), ground(x + 1, y), ground(x, y + 1), ground(x - 1, y)]
    cover = tuple(0 if tile in tiles else LOW_COVER for tile in beside)
    assert fight.map.cover_around(here) == cover
    choices = choices_for(fight, fight.units[1])
    assert {step.to for step in choices.steps} == tiles - {here, ground(2, 2)}
    assert fight.sight["soldiers"] == tiles
    assert here in choices.throws
    events = fight.submit(ThrowGrenade(1, here))
    assert UnitDamaged(1, 3, 96) in events
    assert damaged(events)


def test_a_setup_that_cannot_be_played_is_an_error() -> None:
    with pytest.raises(ValueError, match="cannot last 0 turns"):
        battle(field(), soldier(2, 5), alien(8, 5), max_turns=0)
    with pytest.raises(ValueError, match="cannot have 0 as its hp"):
        battle(field(), soldier(2, 5), alien(8, 5, hp=0))


def test_a_building_can_only_fall_where_there_is_room_to_land() -> None:
    places = (ground(0, 0), ground(1, 0))
    roof = tuple(place._replace(level=1) for place in places)
    data = field(width=2, height=1, roof=roof)
    hut = Structure(
        name="Hut", tiles=(*places, *roof), obstacles=(), links=(), supports=(), needs=0
    )
    data = replace(data, structures=(hut,))
    units = (soldier(0, 0), alien(1, 0))
    battle(data, *units)
    with pytest.raises(ValueError, match="needs room for everybody"):
        battle(data, *units, unit(3, "aliens", roof[0]))
