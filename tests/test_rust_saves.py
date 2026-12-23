"""The save files of the SimMediator in Rust, compared with hashlib and the Python sim engine.

If the code that writes a checksum also checked it, both could be wrong in the same way.
"""

import json
import subprocess
import sys
from collections import Counter
from collections.abc import Iterable, Sequence
from hashlib import sha256
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest

from rare_fights import Refused, rare_fights
from rust_engine import ENGINE
from rust_engine import text as to_json
from xpired import codec
from xpired.battle import Battle
from xpired.events import (
    FORMAT,
    BattleEnded,
    BattleStarted,
    BuildingCollapsed,
    EndTurn,
    Order,
    OrderGiven,
)

SAVE_FORMAT = 15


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
