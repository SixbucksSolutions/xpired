"""Where a grenade can fly, and what it breaks on its way."""

from unittest.mock import ANY

import pytest

from helpers import battle, crate, field, ground, pane, unit, wall
from houses import STAIRS_TO_THE_ROOF
from scenes import FLAT_HOUSE, around, at
from xpired.battle import Battle, IllegalOrderError, can_throw
from xpired.battle_map import BattleMap
from xpired.bots import HUNTER, Bot, view_for
from xpired.events import (
    Event,
    GrenadeExploded,
    ObstacleDamaged,
    ThrowGrenade,
)
from xpired.games import choices_for
from xpired.map_data import HIGH, STOREY, WEST_EDGE, Edge, MapData, ObstacleData, Position
from xpired.weapons import FRAG

THROWER, TARGET = ground(3, 5), ground(8, 5)


def towers(*rows: int, height: int = 3 * STOREY) -> list[ObstacleData]:
    """Put something in column 5 of these rows that is too high to throw over."""
    return [crate(y + 1, 5, y, height) for y in rows]


def with_a_scout(data: MapData, *, target: Position = TARGET, scout: Position) -> Battle:
    """Put the thrower on one side of something, and a friend where it sees the alien."""
    return battle(
        data, unit(1, "soldiers", THROWER), unit(3, "soldiers", scout), unit(2, "aliens", target)
    )


def order_of_a_bot(fight: Battle) -> object:
    return Bot(fight.setup, "soldiers", HUNTER).next_order(view_for(fight, "soldiers"))[0]


def test_nobody_throws_through_something_solid() -> None:
    fight = with_a_scout(field(*towers(*range(12))), scout=ground(9, 11))
    assert TARGET in fight.sight["soldiers"]
    before = list(fight.events)
    with pytest.raises(IllegalOrderError, match="Something solid is in the way of a throw"):
        fight.submit(ThrowGrenade(1, TARGET))
    assert fight.events == before
    assert fight.units[1].grenades
    assert TARGET not in choices_for(fight, fight.units[1]).throws
    assert TARGET in choices_for(fight, fight.units[3]).throws


def test_a_grenade_flies_over_a_wall() -> None:
    fight = with_a_scout(field(*towers(*range(12), height=HIGH)), scout=ground(9, 11))
    assert not fight.map.sight.can_see(THROWER, TARGET)
    assert TARGET in choices_for(fight, fight.units[1]).throws
    fight.submit(ThrowGrenade(1, TARGET))
    assert fight.units[2].hp == 2


def test_somebody_leans_out_to_throw() -> None:
    fight = battle(
        field(crate(1, 4, 5, 3 * STOREY)), unit(1, "soldiers", THROWER), unit(2, "aliens", TARGET)
    )
    assert not fight.map.sight.clear_arc(THROWER, TARGET)
    fight.submit(ThrowGrenade(1, TARGET))
    assert fight.units[2].hp == 2


def test_somebody_on_the_side_has_to_see_the_tile() -> None:
    fight = battle(
        field(*towers(*range(12), height=HIGH)),
        unit(1, "soldiers", THROWER),
        unit(2, "aliens", TARGET),
    )
    with pytest.raises(IllegalOrderError, match="Nobody on this side can see that tile"):
        fight.submit(ThrowGrenade(1, TARGET))
    assert can_throw(fight.map, THROWER, TARGET)
    assert TARGET not in choices_for(fight, fight.units[1]).throws


def test_a_grenade_flies_over_one_floor_and_not_over_two() -> None:
    # Both houses are 3 deep from north to south, with low walls around their flat roofs.
    north, south = at(3, -2), at(3, 4)
    low, high = (BattleMap(around(house)) for house in (STAIRS_TO_THE_ROOF, FLAT_HOUSE))
    for one, other in ((north, south), (south, north)):
        assert not low.sight.can_see(one, other)
        assert can_throw(low, one, other)
        assert not can_throw(high, one, other)


@pytest.mark.parametrize("wide", [1, 2, 3, 6])
def test_only_a_narrow_house_with_two_floors_is_low_enough(wide: int) -> None:
    for floors, most in ((1, 6), (2, 2), (3, 0)):
        block = [crate(x + 1, x, 0, floors * STOREY) for x in range(4, 4 + wide)]
        battle_map = BattleMap(field(*block, height=1))
        ways = [
            can_throw(battle_map, ground(west, 0), ground(east, 0))
            for west in range(4)
            for east in range(4 + wide, 12)
            if east - west <= FRAG.reach
        ]
        assert any(ways) == (wide <= most)


def test_a_ceiling_stops_a_grenade() -> None:
    # The wall in the middle of a wide room is low enough, but the roof is not.
    room = tuple(Position(x, y, 1) for x in range(12) for y in range(12))
    walls = towers(*range(12), height=HIGH)
    for roof in ((), room):
        fight = with_a_scout(field(*walls, roof=roof), scout=ground(9, 11))
        assert TARGET in fight.sight["soldiers"]
        assert (TARGET in choices_for(fight, fight.units[1]).throws) == (not roof)
    # Nobody throws from the ground up through the floor above them either.
    fight = with_a_scout(field(roof=room), target=Position(6, 5, 1), scout=Position(9, 5, 1))
    with pytest.raises(IllegalOrderError, match="Something solid"):
        fight.submit(ThrowGrenade(1, Position(6, 5, 1)))


def happened(events: list[Event]) -> list[Event]:
    return [event for event in events if isinstance(event, ObstacleDamaged | GrenadeExploded)]


def test_a_grenade_breaks_the_glass_it_flies_through() -> None:
    # The first pane is too far away for the blast. The roof keeps the grenade from flying higher.
    roof = tuple(Position(x, y, 1) for x in range(12) for y in range(12))
    glass = [pane(y + 1, Edge(5, y, 0, WEST_EDGE), hp=30) for y in range(12)]
    fight = battle(
        field(*glass, roof=roof), unit(1, "soldiers", THROWER), unit(2, "aliens", TARGET)
    )
    assert happened(fight.submit(ThrowGrenade(1, TARGET))) == [
        ObstacleDamaged(6, 30, 0),
        GrenadeExploded(1, TARGET, ANY),
    ]
    assert fight.units[2].hp == 2


def test_a_grenade_flies_over_glass_when_it_can() -> None:
    # Where the glass is, an arc is higher than its top.
    glass = [pane(y + 1, Edge(5, y, 0, WEST_EDGE)) for y in range(12)]
    fight = battle(field(*glass), unit(1, "soldiers", THROWER), unit(2, "aliens", TARGET))
    assert fight.map.sight.shattered_by(THROWER, TARGET) == (6,)
    assert happened(fight.submit(ThrowGrenade(1, TARGET))) == [GrenadeExploded(1, TARGET, ANY)]


def test_a_grenade_flies_around_glass_when_it_can() -> None:
    # The thrower cannot throw over the pillar or the glass, but there is no glass in row 4.
    roof = tuple(Position(x, y, 1) for x in range(12) for y in range(12))
    glass = [pane(y + 1, Edge(4, y, 0, WEST_EDGE)) for y in range(5, 12)]
    data = field(*glass, crate(30, 3, 6, HIGH), wall(31, Edge(3, 5, 0, WEST_EDGE), HIGH), roof=roof)
    fight = battle(data, unit(1, "soldiers", THROWER), unit(2, "aliens", TARGET))
    straight, *around_it = fight.map.sight.sight_lines(THROWER, TARGET)
    assert fight.map.sight.shattered_by(*straight)
    assert around_it
    events = happened(fight.submit(ThrowGrenade(1, TARGET)))
    assert events == [GrenadeExploded(1, TARGET, ANY)]


def test_a_bot_throws_only_where_a_grenade_can_fly() -> None:
    for height, throws in ((HIGH, True), (3 * STOREY, False)):
        data = field(*towers(*range(12), height=height))
        fight = with_a_scout(data, scout=ground(9, 11))
        fight.units[3].grenades = ()
        fight.units[2].hp = 1
        assert (order_of_a_bot(fight) == ThrowGrenade(1, TARGET)) == throws
