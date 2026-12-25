"""Write saves for the check of what the game in Unreal shows.

    uv run python tests/saves_to_show.py FOLDER

These are the small saved battles in which rare things happen, such as a building that collapses,
and the beginning of some battles of the usual size. This prints one object in JSON: the ID of each
by its name, and all orders of the soldiers in the battle `to-follow`.
"""

import json
import sys
from pathlib import Path

from write_saved_battles import SAVES, id_for, save_of
from xpired import codec
from xpired.battle import Battle
from xpired.bots import play
from xpired.events import OrderGiven
from xpired.scenario import new_battle

# The first one has slopes and doors on the way of the soldiers, the second one many bushes, and the
# third one a hill.
SEEDS = [24, 9, 29]
# The last shot of this one is inside a house, and the soldiers win with it.
SEED_TO_FOLLOW = 2645


def main() -> None:
    saves = {file.stem: file.read_bytes() for file in sorted(SAVES.glob("*.jsonl"))}
    for seed in SEEDS:
        name = f"seed-{seed}"
        saves[name] = save_of(Battle(new_battle(seed)), id_for(name))
    fight = play(new_battle(SEED_TO_FOLLOW))
    saves["to-follow"] = save_of(Battle(fight.setup), id_for("to-follow"))
    given = [event for event in fight.events if isinstance(event, OrderGiven)]
    orders = [codec.encode(event.order) for event in given if event.side == "soldiers"]
    for name, save in saves.items():
        folder = Path(sys.argv[1]) / id_for(name)
        folder.mkdir(parents=True)
        (folder / "save.jsonl").write_bytes(save)
    print(json.dumps({"ids": {name: id_for(name) for name in saves}, "orders": orders}))


if __name__ == "__main__":
    main()
