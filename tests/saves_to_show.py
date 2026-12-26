"""Write saves for the check of what the game in Unreal shows.

    uv run python tests/saves_to_show.py FOLDER

These are the small saved battles in which rare things happen, such as a building that collapses,
and the beginning of some battles of the usual size. This prints one object in JSON: the ID of each
by its name, and all orders of the soldiers in the battle `to-follow`.
"""

import json
import sys
from dataclasses import replace
from pathlib import Path

from write_saved_battles import SAVES, id_for, save_of
from xpired import codec
from xpired.battle import Battle
from xpired.bots import play
from xpired.events import FORMAT, BattleStarted, OrderGiven
from xpired.scenario import new_battle

# The first one has slopes and doors on the way of the soldiers, the second one many bushes, and the
# third one a hill.
SEEDS = [24, 9, 29]
# The last shot of this one is inside a house, and the soldiers win with it.
SEED_TO_FOLLOW = 2645


def people_in_a_hut(*, of_ours: bool = True) -> Battle:
    """Put people in the hut of a saved battle, on its roof and beside it. One grenade is enough.

    Without `of_ours`, only aliens are in it and on it, and all soldiers are beside it.
    """
    lines = (SAVES / "forgotten-in-a-collapse.jsonl").read_text(encoding="utf-8").splitlines()
    start = json.loads(lines[2])["battle_setup"]
    setup = codec.decode(BattleStarted, {"type": BattleStarted.tag, "format": FORMAT, **start})
    thrower, *_ = setup.units
    alien = next(unit for unit in setup.units if unit.side == "aliens")
    # Nobody dies before the hut does, and the aliens stay where they are.
    ours = [((2, 4, 0), thrower.grenades), ((8, 5, 0), ()), ((8, 4, 1), ()), ((8, 2, 0), ())]
    if not of_ours:
        ours[1:3] = [((8, 1, 0), ()), ((7, 1, 0), ())]
    theirs = [(10, 5, 0), (10, 5, 1), (15, 12, 0)]
    soldiers = [
        replace(thrower, id=number, name=f"Unit {number}", position=at, hp=30, grenades=grenades)
        for number, (at, grenades) in enumerate(ours, 1)
    ]
    aliens = [
        replace(alien, id=number, name=f"Unit {number}", position=at, hp=30, speed=1, grenades=())
        for number, at in enumerate(theirs, 7)
    ]
    return Battle(replace(setup, units=(*soldiers, *aliens)))


def main() -> None:
    saves = {file.stem: file.read_bytes() for file in sorted(SAVES.glob("*.jsonl"))}
    for seed in SEEDS:
        name = f"seed-{seed}"
        saves[name] = save_of(Battle(new_battle(seed)), id_for(name))
    fight = play(new_battle(SEED_TO_FOLLOW))
    saves["to-follow"] = save_of(Battle(fight.setup), id_for("to-follow"))
    saves["people-in-a-hut"] = save_of(people_in_a_hut(), id_for("people-in-a-hut"))
    name = "aliens-in-a-hut"
    saves[name] = save_of(people_in_a_hut(of_ours=False), id_for(name))
    given = [event for event in fight.events if isinstance(event, OrderGiven)]
    # The same battle right before that shot, for somebody who wants to give the order.
    before_the_end = Battle(fight.setup)
    for event in given[:-1]:
        before_the_end.submit(event.order)
    saves["last-shot"] = save_of(before_the_end, id_for("last-shot"))
    orders = [codec.encode(event.order) for event in given if event.side == "soldiers"]
    for name, save in saves.items():
        folder = Path(sys.argv[1]) / id_for(name)
        folder.mkdir(parents=True)
        (folder / "save.jsonl").write_bytes(save)
    print(json.dumps({"ids": {name: id_for(name) for name in saves}, "orders": orders}))


if __name__ == "__main__":
    main()
