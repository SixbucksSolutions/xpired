"""Make the longest battles that the rules allow, to measure how long it takes to load them.

    uv run python tests/longest_battles.py FOLDER

This writes a save of each into the folder, as the SimMediator does, and prints their IDs.
"""

import sys
from collections.abc import Callable
from dataclasses import replace
from itertools import count
from pathlib import Path

from fight_orders import path_to
from landscapes import with_floors, with_hills
from write_saved_battles import id_for, save_of
from xpired.battle import Battle
from xpired.choices import choices_for
from xpired.events import BattleStarted, EndTurn, Move
from xpired.scenario import new_battle


def with_more_floors() -> BattleStarted:
    """Return a battle with large buildings, so that more floors on them make a large map."""
    setup = new_battle(32)
    return replace(setup, map=with_floors(setup.map))


def with_three_floors() -> BattleStarted:
    """Return the first battle on a map with one of the tallest buildings there are."""
    setups = map(new_battle, count())
    return next(each for each in setups if any(tile.level == 3 for tile in each.map.tiles))


STARTS: dict[str, Callable[[], BattleStarted]] = {
    "more floors": with_more_floors,
    "three floors": with_three_floors,
}


def longest_battle(setup: BattleStarted) -> Battle:
    units = tuple(replace(each, hp=500) for each in setup.units)
    return everybody_walks(replace(setup, map=with_hills(setup.map), units=units))


def everybody_walks(setup: BattleStarted) -> Battle:
    """Let everybody walk as far as they can with every action, which takes the longest to replay.

    Both teams look around after every step, and nobody may die before the time is up.
    """
    battle = Battle(setup)
    while not battle.ended:
        for unit in battle.living(battle.active):
            while unit.actions:
                choices = choices_for(battle, unit)
                farthest = max(choices.steps, key=lambda step: (step.cost, step.to))
                battle.submit(Move(unit.id, path_to(choices, farthest.to)))
        battle.submit(EndTurn())
    return battle


def main() -> None:
    for name, start in STARTS.items():
        battle_id = id_for(name)
        save = Path(sys.argv[1]) / battle_id / "save.jsonl"
        save.parent.mkdir(parents=True)
        save.write_bytes(save_of(longest_battle(start()), battle_id))
        print(battle_id)


if __name__ == "__main__":
    main()
