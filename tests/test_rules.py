"""The version of the rules has to go up when anything about the balance changes."""

import json
from dataclasses import replace
from hashlib import sha256

from xpired import codec
from xpired.drawing import (
    BLOCKS,
    FEWEST_SUPPORTS,
    LADDER_COST,
    PARAPET,
    STAIRS_COST,
    TERRAIN,
    WALLS,
)
from xpired.map_data import ANYTHING, Position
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

# Raise the version in `rules.py` whenever something about the balance changes, and then record both
# of these again. The fingerprint is a hash of all numbers of the balance. It cannot say which one
# changed, but no change gets past it.
VERSION = 3
FINGERPRINT = "e7013927534f3916"


def test_the_version_goes_up_when_the_balance_changes() -> None:
    setup = new_battle(1)
    balance = (
        replace(RULES, version=0),
        MAX_TURNS,
        # Where units start is up to the map, and no question of balance.
        tuple(replace(unit, position=Position(0, 0, 0)) for unit in setup.units),
        tuple(TERRAIN.values()),
        # How much cover something gives, and whether people get over it, follows from the rest.
        tuple(
            (kind, kind.cover, kind.crossable)
            for kind in (*WALLS.values(), *BLOCKS.values(), PARAPET)
        ),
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
