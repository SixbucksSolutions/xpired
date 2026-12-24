"""Which line a shot takes, and what that means for the cover of its target."""

from dataclasses import replace

import pytest

from helpers import battle, field, ground, unit, wall
from twins import without_rust
from xpired.battle import Battle, shot_odds
from xpired.battle_map import BattleMap
from xpired.bots import HUNTER, Bot, view_for
from xpired.events import (
    EndTurn,
    Event,
    Move,
    ObstacleDamaged,
    Overwatch,
    Shoot,
    ShotFired,
    Weapon,
)
from xpired.games import choices_for
from xpired.map_data import (
    HIGH,
    HIGH_COVER,
    LOW,
    LOW_COVER,
    NORTH_EDGE,
    WEST_EDGE,
    Edge,
    Position,
)
from xpired.weapons import AUTOCANNON, RIFLE

SHOOTER = ground(5, 5)
IN_THE_EAST = ground(8, 4)
IN_THE_WEST = ground(2, 4)


def around_the_corner(target: Position, weapon: Weapon = RIFLE) -> Battle:
    """Put high walls east and west of the shooter, and a low one south of the target.

    Out of the southern tile, the shooter would hit that wall. Out of the northern one, it is not
    in the way.
    """
    data = field(
        wall(1, Edge(5, 5, 0, WEST_EDGE), HIGH),
        wall(2, Edge(6, 5, 0, WEST_EDGE), HIGH),
        wall(3, Edge(target.x, 5, 0, NORTH_EDGE), LOW),
    )
    # No bot stands here with a grenade.
    shooter = replace(unit(1, "soldiers", SHOOTER, weapon), grenades=())
    return battle(data, shooter, unit(2, "aliens", target, hp=99))


def fired(events: list[Event]) -> ShotFired:
    return next(event for event in events if isinstance(event, ShotFired))


@pytest.mark.parametrize("target", [IN_THE_EAST, IN_THE_WEST])
def test_leaning_out_can_flank_somebody(target: Position) -> None:
    fight = around_the_corner(target)
    assert fight.map.cover(target, SHOOTER) == (LOW_COVER, 3)
    shot = fired(fight.submit(Shoot(1, 2)))
    assert (shot.start, shot.end) == (ground(5, 4), target)
    # The target is 3 tiles away, and each of the two below 5 adds 6.
    assert (shot.chance, shot.cover, shot.flanked) == (82, 0, True)


@pytest.mark.parametrize("target", [IN_THE_EAST, IN_THE_WEST])
def test_a_wall_beside_the_line_takes_no_damage(target: Position) -> None:
    # An autocannon damages the target's cover with every shot.
    events = around_the_corner(target, AUTOCANNON).submit(Shoot(1, 2))
    assert not [event for event in events if isinstance(event, ObstacleDamaged)]


@pytest.mark.parametrize("target", [IN_THE_EAST, IN_THE_WEST])
def test_the_chance_offered_expected_and_used_is_the_same(target: Position) -> None:
    fight = around_the_corner(target)
    (offered,) = choices_for(fight, fight.units[1]).shots
    order, why = Bot(fight.setup, "soldiers", HUNTER).next_order(view_for(fight, "soldiers"))
    assert (order, why) == (Shoot(1, 2), f"Best shot available, {offered.chance}%")
    shot = fired(fight.submit(order))
    assert (shot.chance, shot.cover, shot.flanked) == (
        offered.chance,
        offered.cover,
        offered.flanked,
    )


def test_a_shot_on_overwatch_takes_the_same_line() -> None:
    fight = around_the_corner(IN_THE_EAST)
    without_rust(fight)
    fight.units[2].position = ground(8, 3)
    fight.submit(Overwatch(1))
    fight.submit(EndTurn())
    shot = fired(fight.submit(Move(2, (IN_THE_EAST,))))
    assert shot.reaction
    assert (shot.start, shot.cover, shot.chance) == (ground(5, 4), 0, 82 * 70 // 100)


def test_the_first_of_several_lines_without_cover_is_taken() -> None:
    # Around a wall in the east, a unit leans south before it leans north. Between two tiles, the
    # one farther west leans first.
    walls = [wall(1, Edge(4, 5, 0, WEST_EDGE), HIGH), wall(2, Edge(8, 5, 0, WEST_EDGE), HIGH)]
    west, east = ground(3, 5), ground(8, 5)
    battle_map = BattleMap(field(*walls[:1]))
    assert battle_map.sight.sight_lines(west, east) == (
        (ground(3, 6), east),
        (ground(3, 4), east),
    )
    for start, end in ((west, east), (east, west)):
        shooter = unit(1, "soldiers", start)
        odds = shot_odds(battle_map, shooter, start, end)
        assert {odds.start, odds.end} == {ground(3, 6), east}
        assert (odds.start == east) == (start == east)


def test_somebody_who_leans_out_has_the_cover_around_their_own_tile() -> None:
    target = ground(8, 5)
    battle_map = BattleMap(field(wall(1, Edge(8, 5, 0, WEST_EDGE), HIGH)))
    shooter = unit(1, "soldiers", ground(2, 5))
    odds = shot_odds(battle_map, shooter, shooter.position, target)
    assert odds.end == ground(8, 4)
    assert (odds.cover, odds.cover_owner) == (HIGH_COVER, 1)


def test_distance_counts_from_where_the_shooter_stands() -> None:
    # The only way to lean is one tile closer, where a rifle would hit more often.
    data = field(wall(1, Edge(6, 5, 0, WEST_EDGE), HIGH), wall(2, Edge(5, 6, 0, NORTH_EDGE), HIGH))
    odds = shot_odds(BattleMap(data), unit(1, "soldiers", SHOOTER), SHOOTER, ground(9, 2))
    assert odds.start == ground(5, 4)
    assert odds.chance == 70
