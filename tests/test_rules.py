"""The set of rules that a battle saves, and everything that has to follow it."""

import json
from dataclasses import replace
from hashlib import sha256
from pathlib import Path

from xpired import codec
from xpired.battle import first_difference, replay
from xpired.bots import play
from xpired.drawing import (
    BLOCKS,
    FEWEST_SUPPORTS,
    LADDER_COST,
    PARAPET,
    STAIRS_COST,
    TERRAIN,
    WALLS,
)
from xpired.events import (
    SIDES,
    BattleStarted,
    TeamBriefed,
)
from xpired.games import Games
from xpired.map_data import (
    ANYTHING,
    Position,
)
from xpired.rules import RULES, Rules
from xpired.scenario import MAX_TURNS, new_battle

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


def test_a_battle_with_other_rules_continues_under_them(tmp_path: Path) -> None:
    setup = new_battle(0)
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
