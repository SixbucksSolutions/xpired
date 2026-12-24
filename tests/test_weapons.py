"""What each weapon is good for. Python writes their numbers for Rust."""

from dataclasses import replace

from helpers import battle, field, ground, unit, wall
from xpired.battle import critical_chance, has_shot, shot_odds
from xpired.battle_map import BattleMap
from xpired.events import Shoot, ShotFired, Weapon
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


def test_only_the_autocannon_opens_the_way_even_when_it_misses() -> None:
    # Hardly any shot hits, or even gets as far as the wall.
    unlucky = replace(RULES, lowest_chance=0, highest_chance=1)
    opened: list[Weapon] = []
    for weapon in WEAPONS:
        thin = replace(wall(1, Edge(9, 5, 0, WEST_EDGE), HIGH), cover=1)
        shooter, target = (
            unit(1, "soldiers", ground(3, 5), weapon),
            unit(2, "aliens", ground(9, 5)),
        )
        fight = battle(field(thin), shooter, target, rules=unlucky)
        (shot,) = [each for each in fight.submit(Shoot(1, 2)) if isinstance(each, ShotFired)]
        assert shot.result == "miss"
        if 1 not in fight.map.obstacles:
            opened.append(weapon)
    assert opened == [AUTOCANNON]
