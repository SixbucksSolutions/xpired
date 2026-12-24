"""Write the saved battles again after FORMAT went up, from their own setups and orders.

    uv run python tests/write_saved_battles.py

The sim engine in Rust says what happens in them. The one in Python has to say the same, or this
writes nothing (ADR0003).

They are what notices a rule that changes without a new FORMAT, which would break the battles that
people have saved. So this refuses to change a file whose FORMAT is still the same.

There are two of these numbers. The files in engine/tests/recordings and viewer/tests/battle.jsonl
have the one of the recordings. Those in engine/mediator/tests/saves have the one of the
SimMediator, and are the battles in engine/tests/recordings again, as she saves them.

`--add FILE` adds a recording to both folders. Each battle should be small and show something
that no other one does.
"""

import argparse
import json
import re
import sys
from hashlib import sha256
from pathlib import Path
from typing import Any, NamedTuple
from uuid import UUID

from rust_engine import ENGINE, RustEngine, verdict
from rust_engine import text as to_json
from xpired import codec
from xpired.battle import Battle
from xpired.events import FORMAT, BattleStarted, Order, OrderGiven

ROOT = ENGINE.parent
RECORDINGS = ENGINE / "tests" / "recordings"
SAVES = ENGINE / "mediator" / "tests" / "saves"
# The tests of the viewer read this one.
FOR_THE_VIEWER = ROOT / "viewer" / "tests" / "battle.jsonl"


class CannotWriteError(Exception):
    """A file has to stay as it is, or somebody has to change it by hand first."""


class Played(NamedTuple):
    """A battle that went the same in both sim engines, and the events that Rust gave."""

    battle: Battle
    events: str


class Written(NamedTuple):
    """A file, the FORMAT that it has and gets, and its new text."""

    path: Path
    format: int
    text: str


def save_format() -> int:
    """Return the FORMAT that the SimMediator writes, which is not the one of the recordings."""
    source = ENGINE / "mediator" / "src" / "save_file.rs"
    line = r"pub const FORMAT: u32 = (\d+);"
    found = re.search(line, source.read_text(encoding="utf-8"))
    if found is None:
        raise CannotWriteError(f"There is no FORMAT in {source}.")
    return int(found[1])


def checksum(lines: bytes) -> dict[str, str]:
    return {"algo": "sha2-256", "value": sha256(lines).hexdigest()}


def replay_checksum(battle: Battle) -> dict[str, str]:
    """Return the checksum of all events of a battle, worked out by the sim engine in Python."""
    return checksum("".join(map(_line_of, battle.events)).encode())


def _line_of(event: object) -> str:
    """Write an event as the SimMediator does for her checksum.

    Recordings have two more fields: the format, and why an order was given.
    """
    fields: dict[str, Any] = codec.encode(event)
    if isinstance(event, BattleStarted):
        del fields["format"]
    if isinstance(event, OrderGiven):
        del fields["why"]
    return to_json(fields) + "\n"


def id_for(name: str) -> str:
    """Make an ID that is always the same for a name, and looks like a random one."""
    return str(UUID(bytes=sha256(name.encode()).digest()[:16], version=4))


def save_of(battle: Battle, battle_id: str) -> bytes:
    """Write a save without any help from Rust."""
    start = codec.encode(battle.setup)
    del start["type"], start["format"]
    label = {
        "battle_id": battle_id,
        "turn": battle.turn,
        "is_over": battle.ended is not None,
        "winner": battle.ended and battle.ended.winner,
        "saved_at": 0,
    }
    orders = [event.order for event in battle.events if isinstance(event, OrderGiven)]
    lines = [
        {"format": save_format()},
        {"label": label},
        {"battle_setup": start},
        *({"order": order} for order in orders),
        {"replay_checksum": replay_checksum(battle)},
    ]
    above = "".join(to_json(line) + "\n" for line in lines).encode()
    return above + to_json({"file_checksum": checksum(above)}).encode() + b"\n"


def play_again(path: Path, rust: RustEngine) -> Played:
    """Run a recording of any FORMAT again. Only its setup and its orders matter, and no event."""
    lines = [json.loads(line) for line in codec.lines_of(path.read_text(encoding="utf-8"))]
    try:
        setup = codec.decode(BattleStarted, lines[0] | {"format": FORMAT})
        given = [
            (number, codec.decode(Order, line["order"]), line["why"])
            for number, line in enumerate(lines, start=1)
            if line["type"] == "order_given"
        ]
    except ValueError as error:
        raise CannotWriteError(
            f"{path.name}: {error}\n  Give its setup and its orders the new layout by hand first."
        ) from error
    events = _events_of(path, rust.ask({"ask": "start_battle", "setup": setup}))
    for number, order, why in given:
        answer = rust.ask({"ask": "submit", "order": order, "why": why})
        events += _events_of(path, answer, f" in line {number}")
    known_good = "".join(to_json(event) + "\n" for event in events)
    differs = CannotWriteError(f"{path.name}: Python plays it in another way.\n  {verdict(1)}")
    try:
        battle = Battle(setup)
        for _, order, why in given:
            battle.submit(order, why)
    except ValueError as error:
        raise differs from error
    if codec.to_lines(battle.events) != known_good:
        raise differs
    return Played(battle, known_good)


def _events_of(path: Path, answer: str, where: str = "") -> list[dict[str, Any]]:
    """Return the events in an answer from Rust, or raise an error that says why it refused."""
    found: dict[str, Any] = json.loads(answer)
    if "events" not in found:
        raise CannotWriteError(
            f"{path.name}: The setup or an order{where} is not allowed any more: {answer}\n"
            "  Change it in the file, or delete the orders from there on."
        )
    return found["events"]


def format_of(path: Path) -> int | None:
    """Return the FORMAT that a file has now, or None if there is no such file."""
    if not path.exists():
        return None
    first: dict[str, Any] = json.loads(path.read_text(encoding="utf-8").split("\n", 1)[0])
    return first["format"]


def write(added: Path | None) -> int:
    """Write every file that changes, or none if one of them must not change."""
    sources = [*sorted(RECORDINGS.glob("*.jsonl")), FOR_THE_VIEWER]
    files: list[Written] = []
    with RustEngine() as rust:
        for source in [*sources, *([added] if added else [])]:
            battle, events = play_again(source, rust)
            path = RECORDINGS / source.name if source == added else source
            files.append(Written(path, FORMAT, events))
            if source != FOR_THE_VIEWER:
                save = save_of(battle, id_for(source.stem))
                files.append(Written(SAVES / source.name, save_format(), save.decode()))
    changed = [
        file
        for file in files
        if not file.path.exists() or file.path.read_text(encoding="utf-8") != file.text
    ]
    refused = [file.path for file in changed if format_of(file.path) == file.format]
    if refused:
        names = "\n".join(f"  {path.relative_to(ROOT)}" for path in refused)
        raise CannotWriteError(
            f"These would change, but their FORMAT is still the same:\n{names}\n"
            "Raise it first, in every place that AGENTS.md names, or undo what changed the rules."
        )
    for file in changed:
        file.path.write_text(file.text, encoding="utf-8", newline="\n")
    return len(changed)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--add", type=Path, metavar="FILE", help="a recording to add")
    try:
        written = write(parser.parse_args().add)
    except CannotWriteError as error:
        print(error)
        return 1
    print(f"Wrote {written} files.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
