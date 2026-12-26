"""Check that battles between bots still go as they did on every other computer (ADR0008).

    uv run python tests/check_fingerprints.py

The sim engine in Rust plays 600 battles, and the SimMediator saves 200, with seeds from 0 to
2^256 - 1. All 600 together give one number, and so do all 200. This program knows the right ones.
`--python` lets the sim engine in Python play the 600 as well, which takes longer.
"""

import argparse
import json
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from compare_battles import digest_of, fingerprint_of, listed, result
from rust_engine import ENGINE, RustEngine, text
from seeds import spread

# These two numbers stand nowhere else. The first covers 600 battles, all events after the setup.
# The second covers 200 saves, from the line of the setup to the replay_checksum.
#
# A hash such as SHA2-256 turns a text of any length into a short number. When one letter of the
# text is another one, so is the number. So one number is enough to check hundreds of battles, but
# it cannot tell which of them changed.
BATTLES = "343e9b6febc22409"
SAVES = "31e93dc4ce1daa0cad8dd1cd7fe6f1d2c4942ce278c9704cfcf5a3f26f1c5543"

WHAT_TO_DO = """\
Rules, maps, bots, random numbers or saves have changed, or this computer gives other results.
  If nobody meant to change them, find the mistake. tests/compare_battles.py lists the battles that
  went another way.
  If the change was meant, write the new number into tests/check_fingerprints.py. Has a rule or an
  event changed, and not only maps or bots? Then every FORMAT has to go up too (AGENTS.md). Have
  random numbers changed? Then all six results of ADR0008 have to agree first."""


def battles_in_rust() -> str:
    """Return the fingerprint that tests/compare_battles.py prints, from battles played in Rust."""

    def digest(seed: int) -> str:
        setup = json.loads(rust.ask({"ask": "new_battle", "seed": str(seed)}))
        rust.ask({"ask": "start_battle", "setup": setup})
        # The first event holds the map and the rules.
        events = json.loads(rust.ask({"ask": "play"}))["events"][1:]
        return digest_of("".join(f"{text(event)}\n" for event in events))

    with RustEngine() as rust:
        return fingerprint_of(listed((seed, digest(seed)) for seed in spread(600)))


def battles_in_python() -> str:
    with ProcessPoolExecutor() as pool:
        results = pool.map(result, spread(600), chunksize=8)
        return fingerprint_of(listed((each.seed, each.digest) for each in results))


def saves_in_rust() -> str:
    build = ["cargo", "build", "--quiet", "--release", "--locked", "--package", "xpired-mediator"]
    subprocess.run(build, cwd=ENGINE, check=True)  # noqa: S603  Nothing here comes from outside
    name = "battles.exe" if sys.platform == "win32" else "battles"
    whole = sha256()
    with TemporaryDirectory() as root:
        for seed in spread(200):
            folder = Path(root, str(seed))
            command = [ENGINE / "target" / "release" / name, "--folder", folder, "play", str(seed)]
            subprocess.run(command, stdout=subprocess.DEVNULL, check=True)  # noqa: S603  Same here
            (save,) = folder.glob("*/save.jsonl")
            # The ID of the battle, the time and the checksum of the file are never the same.
            _, _, *lines, _ = save.read_bytes().splitlines(keepends=True)
            whole.update(b"".join(lines).removesuffix(b"\n"))
    return whole.hexdigest()


def is_right(what: str, expected: str, found: str) -> bool:
    print(f"{what}: {found}{'' if found == expected else f', and not {expected}'}")
    return found == expected


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--python", action="store_true", help="play in the Python engine too")
    arguments = parser.parse_args()
    with ThreadPoolExecutor() as pool:
        battles, saves = pool.submit(battles_in_rust), pool.submit(saves_in_rust)
    right = [
        is_right("600 battles in Rust", BATTLES, battles.result()),
        is_right("200 saves in Rust", SAVES, saves.result()),
    ]
    if arguments.python:
        right.append(is_right("600 battles in Python", BATTLES, battles_in_python()))
    if all(right):
        return 0
    print(WHAT_TO_DO)
    return 1


if __name__ == "__main__":
    sys.exit(main())
