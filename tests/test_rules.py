"""The set of rules that a battle saves, and everything that has to follow it."""

import json
from collections.abc import Callable
from dataclasses import asdict, replace
from hashlib import sha256
from pathlib import Path

import pytest

from helpers import battle, crate, field, ground, pane, unit, wall
from test_collapse import TARGET, village
from twins import without_rust
from xpired import codec
from xpired.battle import Battle, blast_tiles, can_throw, first_difference, replay, shot_odds
from xpired.battle_map import BattleMap
from xpired.bots import CAREFUL, Bot, play, view_for
from xpired.drawing import (
    BLOCKS,
    FEWEST_SUPPORTS,
    GRASS,
    LADDER_COST,
    PARAPET,
    STAIRS_COST,
    TERRAIN,
    WALLS,
    to_map,
)
from xpired.events import (
    SIDES,
    BattleStarted,
    BuildingCollapsed,
    EndTurn,
    Move,
    Overwatch,
    Shoot,
    TeamBriefed,
    ThrowGrenade,
    UnitDamaged,
)
from xpired.games import GameError, Games, choices_for
from xpired.map_data import (
    ANYTHING,
    EXPLOSIONS,
    HIGH,
    LOW,
    WEST_EDGE,
    Edge,
    ObstacleData,
    Position,
)
from xpired.rules import RULES, Rules
from xpired.scenario import MAX_TURNS, new_battle
from xpired.weapons import RIFLE, SHOTGUN, SNIPER_RIFLE

# Everything in this set differs from what a new battle gets.
OTHER = Rules(
    version=99,
    actions_per_turn=3,
    close_range=4,
    height_bonus=15,
    bonus_height=4,
    reaction_percent=80,
    lowest_chance=10,
    highest_chance=90,
    flank_critical_bonus=30,
    critical_damage=3,
    low_cover=15,
    high_cover=35,
    cliff_height=7,
    step_cost=3,
    diagonal_cost=4,
    vault_cost=5,
    easy_step=1,
    highest_step=3,
    eye_height=5,
    lean_height=4,
    glass_height=5,
    throw_height=9,
    blast_height=5,
    fall_damage=1,
    fall_height=4,
    collapse_damage=2,
    rubble_height=3,
    rubble_hp=4,
    rubble_toughness=ANYTHING,
)

# Raise the version in `rules.py` whenever something about the balance changes, and then record
# both of these again.
VERSION = 3
FINGERPRINT = "981927ad470455c9"


def test_the_version_goes_up_when_the_balance_changes() -> None:
    setup = new_battle(1)
    balance = (
        replace(RULES, version=0),
        MAX_TURNS,
        tuple(replace(unit, position=Position(0, 0, 0)) for unit in setup.units),
        tuple(TERRAIN.values()),
        tuple(WALLS.values()),
        tuple(BLOCKS.values()),
        PARAPET,
        FEWEST_SUPPORTS,
        LADDER_COST,
        STAIRS_COST,
    )
    found = sha256(json.dumps(codec.encode(balance)).encode()).hexdigest()[:16]
    assert (RULES.version, found) == (VERSION, FINGERPRINT), (
        "What a new battle starts with has changed. Raise `version` in src/xpired/rules.py, then "
        f"record the new version and the fingerprint {found} in this test. If nothing but a name "
        "changed, keep the version and record only the fingerprint."
    )


def duel(rules: Rules, *obstacles: ObstacleData, distance: int = 7, aim: int = 70) -> Battle:
    shooter = unit(1, "soldiers", ground(1, 5), aim=aim)
    target = unit(2, "aliens", ground(1 + distance, 5), hp=99)
    return battle(field(*obstacles), shooter, target, rules=rules)


def chance(rules: Rules, *, distance: int = 7, aim: int = 70, reaction: bool = False) -> int:
    fight = duel(rules, distance=distance, aim=aim)
    one, two = fight.units[1], fight.units[2]
    odds = shot_odds(fight.map, one.setup, one.position, two.position, reaction=reaction)
    return odds.chance


def chance_from_far_away(rules: Rules) -> int:
    fight = duel(rules)
    shooter = replace(fight.units[1].setup, weapon=SHOTGUN)
    return shot_odds(fight.map, shooter, ground(1, 5), ground(8, 5)).chance


def on_land(rules: Rules, relief: str) -> Battle:
    """Put two enemies at the two ends of one row of tiles."""
    wide = len(relief)
    data = to_map("Land", [GRASS * wide], [" " * (2 * wide + 1)] * 3, relief=[relief])
    ends = unit(1, "soldiers", ground(0, 0)), unit(2, "aliens", ground(wide - 1, 0))
    return battle(data, *ends, rules=rules)


def chance_downhill(rules: Rules) -> int:
    fight = on_land(rules, "8+++++")
    return shot_odds(fight.map, fight.units[1].setup, ground(0, 0), ground(5, 0)).chance


def cover_below(height: int) -> Callable[[Rules], int]:
    return lambda rules: on_land(rules, f"+{height}").map.cover_around(ground(0, 0))[1]


def cover_from_a_ditch(rules: Rules) -> int:
    """Return the cover behind something 7 high that stands in a ditch 4 deep."""
    data = replace(on_land(rules, "+-+").setup.map, obstacles=(crate(1, 1, 0, 7),))
    return BattleMap(data, rules).cover_around(ground(0, 0))[1]


def cost_up(height: int) -> Callable[[Rules], int | None]:
    return lambda rules: on_land(rules, f"+{height}").map.paths.step_cost(
        ground(0, 0), ground(1, 0)
    )


def cost_to(x: int, y: int) -> Callable[[Rules], int | None]:
    """Return what a step from (5, 5) costs. There is a low wall in the east."""
    low = wall(1, Edge(6, 5, 0, WEST_EDGE), LOW)
    return lambda rules: duel(rules, low).map.paths.step_cost(ground(5, 5), ground(x, y))


def is_flanked(rules: Rules) -> bool:
    fight = duel(rules, wall(1, Edge(8, 5, 0, WEST_EDGE), LOW))
    return shot_odds(fight.map, fight.units[1].setup, ground(1, 5), ground(8, 5)).flanked


def critical_damage(rules: Rules) -> int:
    fight = duel(replace(rules, highest_chance=100), aim=200)
    sure = replace(RIFLE, critical=100, damage_low=3, damage_high=3)
    without_rust(fight)
    fight.units[1].setup = replace(fight.units[1].setup, weapon=sure)
    return next(e.amount for e in fight.submit(Shoot(1, 2)) if isinstance(e, UnitDamaged))


def sees_over_a_high_wall(rules: Rules) -> bool:
    row = (wall(y + 1, Edge(5, y, 0, WEST_EDGE), HIGH) for y in range(12))
    return duel(rules, *row).map.sight.can_see(ground(1, 5), ground(8, 5))


def sees_around(height: int) -> Callable[[Rules], bool]:
    in_the_way = crate(1, 2, 5, height)
    return lambda rules: duel(rules, in_the_way).map.sight.can_see(ground(1, 5), ground(8, 5))


def shattered(rules: Rules) -> tuple[int, ...]:
    glass = pane(1, Edge(5, 5, 0, WEST_EDGE))
    return duel(rules, glass).map.sight.shattered_by(ground(1, 5), ground(8, 5))


def throws_over_a_tower(rules: Rules) -> bool:
    towers = (crate(y + 1, 4, y, 3 * HIGH) for y in range(12))
    return can_throw(duel(rules, *towers).map, ground(1, 5), ground(7, 5))


def tiles_in_a_blast(rules: Rules) -> int:
    return len(blast_tiles(on_land(rules, "+4").map, ground(0, 0), 4))


def after_a_collapse(rules: Rules) -> tuple[int, int, int, int, int, int]:
    """Return what is left of somebody on a roof and somebody below, and then the rubble."""
    fight = battle(
        village(4),
        unit(1, "soldiers", ground(2, 4)),
        unit(8, "aliens", Position(10, 5, 1), hp=9),
        unit(9, "aliens", ground(10, 4), hp=9),
        rules=rules,
    )
    fight.submit(ThrowGrenade(1, TARGET))
    fight.submit(EndTurn())
    events = fight.submit(EndTurn())
    rubble = next(e.rubble[0] for e in events if isinstance(e, BuildingCollapsed))
    assert fight.map.obstacle_hp[rubble.id] == rubble.hp
    on_top, below = fight.units[8].hp, fight.units[9].hp
    return on_top, below, rubble.height, rubble.hp, rubble.toughness, rubble.cover


type Question = Callable[[Rules], object]
COLLAPSED = (7, 6, LOW, 6, EXPLOSIONS, 20)

# What to change, a question about a battle, and its answer before and after the change.
EFFECTS: list[tuple[str, int, Question, object, object]] = [
    ("actions_per_turn", 3, lambda r: duel(r).units[1].actions, 2, 3),
    ("close_range", 8, lambda r: chance(r, distance=4), 76, 94),
    ("close_range", 6, chance_from_far_away, 50, 60),
    ("height_bonus", 10, chance_downhill, 90, 80),
    ("bonus_height", 9, chance_downhill, 90, 70),
    ("reaction_percent", 50, lambda r: chance(r, reaction=True), 49, 35),
    ("lowest_chance", 1, lambda r: chance(r, aim=0), 5, 1),
    ("highest_chance", 100, lambda r: chance(r, aim=200), 95, 100),
    (
        "flank_critical_bonus",
        30,
        lambda r: choices_for(fight := duel(r), fight.units[1]).shots[0].critical,
        60,
        40,
    ),
    ("critical_damage", 4, critical_damage, 5, 7),
    ("low_cover", 15, cover_below(4), 20, 15),
    ("low_cover", 25, is_flanked, False, True),
    ("low_cover", 15, after_a_collapse, COLLAPSED, (*COLLAPSED[:5], 15)),
    ("high_cover", 50, cover_below(8), 40, 50),
    ("cliff_height", 5, cover_below(6), 20, 40),
    ("step_cost", 4, cost_to(4, 5), 2, 4),
    ("diagonal_cost", 5, cost_to(4, 4), 3, 5),
    ("vault_cost", 6, cost_to(6, 5), 3, 6),
    ("vault_cost", 6, cost_up(4), 3, 6),
    ("easy_step", 3, cost_up(3), 3, 2),
    ("easy_step", 3, cover_below(3), 20, 0),
    ("easy_step", 3, cover_from_a_ditch, 20, 0),
    ("highest_step", 6, cost_up(5), None, 3),
    ("eye_height", 9, sees_over_a_high_wall, False, True),
    ("lean_height", 9, sees_around(HIGH), True, False),
    ("lean_height", 7, sees_around(7), False, True),
    ("glass_height", 5, shattered, (1,), ()),
    ("throw_height", 40, throws_over_a_tower, False, True),
    ("blast_height", 3, tiles_in_a_blast, 2, 1),
    ("fall_damage", 3, after_a_collapse, COLLAPSED, (6, *COLLAPSED[1:])),
    ("fall_height", 4, after_a_collapse, COLLAPSED, (5, *COLLAPSED[1:])),
    ("collapse_damage", 1, after_a_collapse, COLLAPSED, (7, 8, *COLLAPSED[2:])),
    ("rubble_height", 3, after_a_collapse, COLLAPSED, (7, 6, 3, *COLLAPSED[3:])),
    ("rubble_hp", 2, after_a_collapse, COLLAPSED, (7, 6, LOW, 2, *COLLAPSED[4:])),
    ("rubble_toughness", ANYTHING, after_a_collapse, COLLAPSED, (7, 6, LOW, 6, ANYTHING, 20)),
]


@pytest.mark.parametrize(("name", "value", "question", "before", "after"), EFFECTS)
def test_a_battle_follows_its_own_rules(
    name: str, value: int, question: Question, before: object, after: object
) -> None:
    assert question(RULES) == before
    assert question(replace(RULES, **{name: value})) == after


def test_every_rule_is_tested_above() -> None:
    names = asdict(RULES).keys() - {"version"}
    assert {name for name, *_ in EFFECTS} == names
    assert all(getattr(OTHER, name) != getattr(RULES, name) for name in names)


@pytest.mark.parametrize("seed", range(6))
def test_a_battle_with_other_rules_continues_under_them(tmp_path: Path, seed: int) -> None:
    setup = new_battle(seed)
    usual, other = play(setup), play(replace(setup, rules=OTHER))
    assert other.events[1:] != usual.events[1:]
    codec.save(tmp_path / "1.jsonl", other.events)
    loaded = codec.load(tmp_path / "1.jsonl")
    assert isinstance(loaded[0], BattleStarted)
    assert loaded[0].rules == OTHER
    assert first_difference(loaded, replay(loaded).events) is None
    for side in SIDES:
        start = other.known[side][0]
        assert isinstance(start, TeamBriefed)
        assert start.rules == OTHER
    assert Games(tmp_path).load(1).over


def test_bots_count_on_the_actions_of_the_battle() -> None:
    def orders(rules: Rules) -> list[type]:
        rifle, sniper = (
            unit(number, "soldiers", ground(1, 4 + number), weapon, speed=8)
            for number, weapon in ((1, RIFLE), (2, SNIPER_RIFLE))
        )
        fight = battle(
            field(width=30), rifle, sniper, unit(3, "aliens", ground(28, 5)), rules=rules
        )
        bot = Bot(fight.setup, "soldiers", CAREFUL)
        given: list[type] = []
        for _ in range(3):
            order, _ = bot.next_order(view_for(fight, "soldiers"))
            fight.submit(order)
            given.append(type(order))
        return given

    assert orders(RULES) == [Move, Overwatch, Overwatch]
    # With one more action, the sniper can move and still fire.
    assert orders(replace(RULES, actions_per_turn=3)) == [Move, Overwatch, Move]


def test_nothing_reads_the_version() -> None:
    setup = new_battle(3)
    renamed = replace(setup, rules=replace(RULES, version=7))
    assert play(renamed).events[1:] == play(setup).events[1:]


@pytest.mark.parametrize(
    "changes",
    [
        {"version": 0},
        {"actions_per_turn": 0},
        {"step_cost": 0},
        {"fall_height": 0},
        {"eye_height": 0},
        {"critical_damage": -1},
        {"lowest_chance": 60, "highest_chance": 50},
        {"highest_chance": 101},
        {"reaction_percent": 101},
        {"low_cover": 50},
        {"easy_step": 5},
        {"easy_step": 9, "highest_step": 9},
        {"throw_height": 5},
        {"rubble_toughness": 3},
    ],
)
def test_rules_that_make_no_sense_are_refused(tmp_path: Path, changes: dict[str, int]) -> None:
    setup = replace(new_battle(1), rules=replace(RULES, **changes))
    with pytest.raises(ValueError, match="The rules cannot have"):
        Battle(setup)
    codec.save(tmp_path / "1.jsonl", [setup])
    with pytest.raises(GameError):
        Games(tmp_path).load(1)
