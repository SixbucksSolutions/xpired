"""The save files of the SimMediator in Rust, compared with hashlib and the Python sim engine.

If the code that writes a checksum also checked it, both could be wrong in the same way.
"""

import json
import re
import subprocess
import sys
from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from time import perf_counter
from typing import Any
from uuid import uuid4

import pytest

from landscapes import with_floors, with_hills
from rare_fights import Refused, rare_fights
from rust_engine import ENGINE
from rust_engine import text as to_json
from test_games import LOAD_LIMIT_SECONDS, path_to, with_three_floors
from xpired import codec
from xpired.battle import Battle
from xpired.events import (
    FORMAT,
    BattleEnded,
    BattleStarted,
    BuildingCollapsed,
    EndTurn,
    Move,
    Order,
    OrderGiven,
)
from xpired.games import choices_for
from xpired.scenario import new_battle

SAVE_FORMAT = 16


class Battles:
    """The program that tries out the SimMediator, with a folder for its battles."""

    def __init__(self, folder: Path) -> None:
        name = "battles.exe" if sys.platform == "win32" else "battles"
        self._program = ENGINE / "target" / "release" / name
        self.folder = folder

    def run(self, *words: str) -> str:
        """Run a command that has to work, and return what it prints."""
        command = [self._program, "--folder", self.folder, *words]
        done = subprocess.run(  # noqa: S603  Only a program of this repository gets here
            command, capture_output=True, encoding="utf-8", check=False
        )
        assert done.returncode == 0, done.stderr
        return done.stdout


@pytest.fixture(scope="session")
def built() -> None:
    build = ["cargo", "build", "--quiet", "--release", "--locked", "--package", "xpired-mediator"]
    subprocess.run(build, cwd=ENGINE, check=True)  # noqa: S603  Nothing here comes from outside


@pytest.fixture
def battles(built: None, tmp_path: Path) -> Battles:  # noqa: ARG001  It only has to be there
    return Battles(tmp_path)


def checksum(lines: bytes) -> dict[str, str]:
    return {"algo": "sha2-256", "value": sha256(lines).hexdigest()}


def replay_checksum(setup: BattleStarted, orders: Iterable[Order]) -> dict[str, str]:
    """Return the checksum of what the Python sim engine makes of some orders."""
    battle = Battle(setup)
    for order in orders:
        battle.submit(order, "This is not in the checksum")
    return checksum("".join(map(_line_of, battle.events)).encode())


def _line_of(event: object) -> str:
    """Leave out the two fields that only the recordings of Python have."""
    fields: dict[str, Any] = codec.encode(event)
    if isinstance(event, BattleStarted):
        del fields["format"]
    if isinstance(event, OrderGiven):
        del fields["why"]
    return to_json(fields) + "\n"


def write_save(folder: Path, setup: BattleStarted, orders: Sequence[Order]) -> None:
    """Write a save without any help from Rust."""
    battle_id = str(uuid4())
    start = codec.encode(setup)
    del start["type"], start["format"]
    label = {"battle_id": battle_id, "turn": 1, "is_over": False, "winner": None, "saved_at": 0}
    lines = [
        {"format": SAVE_FORMAT},
        {"label": label},
        {"battle_setup": start},
        *({"order": order} for order in orders),
        {"replay_checksum": replay_checksum(setup, orders)},
    ]
    above = "".join(to_json(line) + "\n" for line in lines).encode()
    save = folder / battle_id / "save.jsonl"
    save.parent.mkdir(parents=True)
    save.write_bytes(above + to_json({"file_checksum": checksum(above)}).encode() + b"\n")


@pytest.mark.parametrize("seed", range(12))
def test_both_checksums_of_a_save_are_right(battles: Battles, seed: int) -> None:
    battles.run("play", str(seed))
    (path,) = battles.folder.glob("*/save.jsonl")
    save = path.read_bytes()
    *above, last = save.splitlines(keepends=True)
    assert json.loads(last) == {"file_checksum": checksum(b"".join(above))}
    first, label, setup, *orders, replayed = map(json.loads, above)
    assert first == {"format": SAVE_FORMAT}
    assert label["label"]["battle_id"] == path.parent.name
    start = codec.decode(BattleStarted, {"format": FORMAT, **setup["battle_setup"]})
    given = [codec.decode(Order, order["order"]) for order in orders]
    assert replayed == {"replay_checksum": replay_checksum(start, given)}

    log = (path.parent / "log.jsonl").read_text(encoding="utf-8")
    head = json.loads(log.splitlines()[0])
    assert head["battle"]["setup_checksum"] == checksum(above[2])


def test_rust_opens_saves_that_python_wrote(battles: Battles) -> None:
    seen: Counter[object] = Counter()
    saves = 0
    for _, setup, script in rare_fights():
        orders = [order for order in script if not isinstance(order, Refused)]
        battle = Battle(setup)
        for order in orders:
            battle.submit(order)
        # Whatever is about to fall comes down, and time runs out.
        while not battle.ended:
            battle.submit(EndTurn())
            orders.append(EndTurn())
        seen.update(type(event) for event in battle.events)
        seen.update(event.reason for event in battle.events if isinstance(event, BattleEnded))
        write_save(battles.folder, setup, orders)
        saves += 1
    assert seen[BuildingCollapsed] > 5
    assert seen["turn_limit"] > 5
    assert seen["eliminated"] > 0

    for save in battles.folder.iterdir():
        assert battles.run("check", save.name).startswith("The save is fine.")
    listed = battles.run("list").splitlines()
    assert sum(line.startswith("Battle ") for line in listed) == saves


def with_more_floors(setup: BattleStarted) -> BattleStarted:
    return replace(setup, map=with_floors(setup.map))


def everybody_walks(setup: BattleStarted) -> list[Order]:
    """Let everybody walk as far as they can with every action, which takes the longest to replay.

    Both teams look around after every step, and nobody may die before the time is up.
    """
    battle = Battle(setup)
    orders: list[Order] = []

    def give(order: Order) -> None:
        battle.submit(order)
        orders.append(order)

    while not battle.ended:
        for unit in battle.living(battle.active):
            while unit.actions:
                choices = choices_for(battle, unit)
                farthest = max(choices.steps, key=lambda step: (step.cost, step.to))
                give(Move(unit.id, path_to(choices, farthest.to)))
        give(EndTurn())
    return orders


@pytest.mark.timing
@pytest.mark.parametrize(
    "start",
    [lambda: with_more_floors(new_battle(32)), with_three_floors],
    ids=["more floors", "three floors"],
)
def test_rust_loads_and_starts_the_longest_battles_in_time(
    battles: Battles, start: Callable[[], BattleStarted]
) -> None:
    setup = start()
    setup = replace(setup, map=with_hills(setup.map))
    tough = replace(setup, units=tuple(replace(each, hp=500) for each in setup.units))
    orders = everybody_walks(tough)
    walks = [order for order in orders if isinstance(order, Move)]
    ends = 2 * setup.max_turns
    assert len(orders) == len(setup.units) * setup.max_turns * setup.rules.actions_per_turn + ends
    assert sum(len(walk.path) for walk in walks) > 5 * len(walks)
    write_save(battles.folder, tough, orders)
    (save,) = battles.folder.iterdir()

    tries = [re.findall(r"(\d+) ms", battles.run("time", save.name)) for _ in range(3)]
    load, again = (min(map(int, times)) / 1000 for times in zip(*tries, strict=True))
    assert load < LOAD_LIMIT_SECONDS
    assert again < LOAD_LIMIT_SECONDS
    # A new battle also needs a map. This even plays it to its end.
    before = perf_counter()
    battles.run("play", setup.seed)
    assert perf_counter() - before < LOAD_LIMIT_SECONDS
