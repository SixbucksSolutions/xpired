"""Write saves for the check of what the game in Unreal shows.

    uv run python tests/saves_to_show.py FOLDER

These are the small saved battles in which rare things happen, such as a building that collapses,
and the beginning of some battles of the usual size. This prints one object in JSON, with the ID of
each by its name.
"""

import json
import sys
from pathlib import Path

from write_saved_battles import SAVES, id_for, save_of
from xpired.battle import Battle
from xpired.scenario import new_battle

# The first one has slopes and doors on the way of the soldiers, the second one many bushes, and the
# third one a hill.
SEEDS = [24, 9, 29]


def main() -> None:
    saves = {file.stem: file.read_bytes() for file in sorted(SAVES.glob("*.jsonl"))}
    for seed in SEEDS:
        name = f"seed-{seed}"
        saves[name] = save_of(Battle(new_battle(seed)), id_for(name))
    for name, save in saves.items():
        folder = Path(sys.argv[1]) / id_for(name)
        folder.mkdir(parents=True)
        (folder / "save.jsonl").write_bytes(save)
    print(json.dumps({name: id_for(name) for name in saves}))


if __name__ == "__main__":
    main()
