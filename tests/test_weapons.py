from dataclasses import replace

import pytest

from helpers import battle, field, ground, unit, wall
from xpired.battle import Battle, IllegalOrderError, critical_chance, has_shot, shot_odds
from xpired.battle_map import BattleMap
from xpired.events import EndTurn, Move, ObstacleDamaged, Overwatch, Shoot, ShotFired, Weapon
from xpired.map_data import HIGH, WEST_EDGE, Edge
from xpired.rules import RULES
from xpired.weapons import AUTOCANNON, RIFLE, SHOTGUN, SNIPER_RIFLE

WEAPONS = (RIFLE, SHOTGUN, SNIPER_RIFLE, AUTOCANNON)


def harm(weapon: Weapon, distance: int, *, actions: int = 2) -> int:
    """Return the average damage of a shot over open ground, in thousandths."""
    shooter = unit(1, "soldiers", ground(0, 5), weapon, sight=9)
    open_field = BattleMap(field(width=24))
    target = ground(distance, 5)
    if actions < weapon.actions or not has_shot(open_field, shooter, shooter.position, target):
        return 0
    odds = shot_odds(open_field, shooter, shooter.position, target)
    average = (weapon.damage_low + weapon.damage_high) * 50 + 2 * critical_chance(
        RULES, shooter, odds
    )
    return odds.chance * average // 10


def best(distance: int, *, actions: int = 2) -> Weapon:
    return max(WEAPONS, key=lambda weapon: harm(weapon, distance, actions=actions))


def test_each_weapon_is_the_best_choice_somewhere() -> None:
    assert best(2) is SHOTGUN
    assert best(8, actions=1) is RIFLE
    assert best(8) is SNIPER_RIFLE
    assert best(15) is SNIPER_RIFLE
    # The autocannon is best against cover, which the test below shows.


def fight_at_a_wall(weapon: Weapon, seed: int) -> Battle:
    """Set up two soldiers against an alien behind a high wall."""
    return battle(
        field(wall(1, Edge(9, 5, 0, WEST_EDGE), HIGH)),
        unit(1, "soldiers", ground(3, 5), weapon),
        unit(2, "soldiers", ground(3, 6)),
        unit(3, "aliens", ground(9, 5), hp=99),
        seed=seed,
    )


def test_only_the_autocannon_always_opens_the_way_for_the_next_soldier() -> None:
    always: list[Weapon] = []
    for weapon in WEAPONS:
        chances: list[int] = []
        for seed in range(40):
            fight = fight_at_a_wall(weapon, seed)
            events = fight.submit(Shoot(1, 3))
            broken = sum(isinstance(event, ObstacleDamaged) for event in events)
            assert broken <= 1
            events = fight.submit(Shoot(2, 3))
            chances += [event.chance for event in events if isinstance(event, ShotFired)]
        assert len(chances) == 40
        if min(chances) == 70:
            always.append(weapon)
    assert always == [AUTOCANNON]


def test_sniper_hits_what_only_a_teammate_sees() -> None:
    fight = battle(
        field(width=24),
        unit(1, "soldiers", ground(0, 5), SNIPER_RIFLE, sight=9),
        unit(2, "soldiers", ground(8, 5), sight=9),
        unit(3, "aliens", ground(15, 5), hp=99),
        unit(4, "aliens", ground(23, 5), hp=99),
    )
    with pytest.raises(IllegalOrderError, match="no shot at Unit 4"):
        fight.submit(Shoot(1, 4))
    assert any(isinstance(event, ShotFired) for event in fight.submit(Shoot(1, 3)))


def test_unseen_enemy_in_reach_of_the_sniper_is_refused() -> None:
    fight = battle(
        field(width=24),
        unit(1, "soldiers", ground(0, 5), SNIPER_RIFLE, sight=9),
        unit(2, "aliens", ground(15, 5), sight=9),
    )
    with pytest.raises(IllegalOrderError, match="no shot at Unit 2"):
        fight.submit(Shoot(1, 2))


def test_sniper_needs_both_actions_to_fire_or_watch() -> None:
    fight = battle(
        field(), unit(1, "soldiers", ground(2, 5), SNIPER_RIFLE), unit(2, "aliens", ground(9, 5))
    )
    fight.submit(Move(1, (ground(2, 6),)))
    for order in (Shoot(1, 2), Overwatch(1)):
        with pytest.raises(IllegalOrderError, match="needs 2 actions"):
            fight.submit(order)


def test_weapons_with_the_same_numbers_play_the_same() -> None:
    renamed = replace(RIFLE, name="Something else")
    results = [
        [e for e in fight_at_a_wall(weapon, 5).submit(Shoot(1, 3)) if isinstance(e, ShotFired)]
        for weapon in (RIFLE, renamed)
    ]
    assert results[0] == results[1]


def test_battle_with_a_sniper_who_has_moved_still_ends_its_turn() -> None:
    fight = battle(
        field(), unit(1, "soldiers", ground(0, 0), SNIPER_RIFLE), unit(2, "aliens", ground(9, 9))
    )
    fight.submit(Move(1, (ground(0, 1),)))
    fight.submit(EndTurn())
    assert fight.active == "aliens"


@pytest.mark.parametrize("spotter", [True, False])
def test_a_sniper_on_overwatch_fires_at_what_only_a_teammate_sees(*, spotter: bool) -> None:
    # Without a spotter, the teammate is there but sees too little.
    fight = battle(
        field(width=24),
        unit(1, "soldiers", ground(0, 5), SNIPER_RIFLE, sight=9),
        unit(2, "soldiers", ground(8, 5), sight=9 if spotter else 3),
        unit(3, "aliens", ground(16, 5), hp=99),
    )
    fight.submit(Overwatch(1))
    fight.submit(EndTurn())
    events = fight.submit(Move(3, (ground(15, 5),)))
    fired = [event.unit for event in events if isinstance(event, ShotFired)]
    assert fired == ([1] if spotter else [])
