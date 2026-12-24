"""Play battles between bots, and list those that no longer go the way they did.

Save how they go before a change, and compare after it:

    uv run python tests/compare_battles.py save before.txt
    uv run python tests/compare_battles.py compare before.txt

Both also count who won and what happened, to show whether battles are still fair. The fingerprint
covers all the battles together. It has to be the same on every computer, and
`tests/check_fingerprints.py` knows the right one for 600 battles.
"""

import argparse
import sys
from collections import Counter
from collections.abc import Iterable
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path
from typing import NamedTuple

from seeds import spread
from xpired import codec
from xpired.bots import play
from xpired.scenario import new_battle


class Result(NamedTuple):
    seed: int
    name: str
    digest: str
    winner: str
    turns: int
    happened: Counter[str]


def digest_of(recording: str) -> str:
    # `recording` is one text and not a list of lines. So this puts a line feed between all of its
    # letters, which does no harm. A change would give every battle another hash, and
    # tests/check_fingerprints.py would need new numbers.
    return sha256("\n".join(recording).encode()).hexdigest()


def listed(digests: Iterable[tuple[int, str]]) -> str:
    return "".join(f"{seed} {digest}\n" for seed, digest in digests)


def fingerprint_of(battles: str) -> str:
    return sha256(battles.encode()).hexdigest()[:16]


def result(seed: int) -> Result:
    fight = play(new_battle(seed))
    # The first event holds the map and the rules, which can change without changing the battle.
    events = fight.events[1:]
    digest = digest_of(codec.to_lines(events))
    happened = Counter(type(event).__name__ for event in events)
    winner = (fight.ended and fight.ended.winner) or "nobody"
    return Result(seed, fight.setup.map.name, digest, winner, fight.turn, happened)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("save", "compare"))
    parser.add_argument("file", type=Path)
    parser.add_argument("--count", type=int, default=600)
    parser.add_argument("--processes", type=int, help="One for each processor if left out")
    arguments = parser.parse_args()
    with ProcessPoolExecutor(arguments.processes) as pool:
        results = list(pool.map(result, spread(arguments.count), chunksize=8))

    winners = Counter(each.winner for each in results)
    happened = sum((each.happened for each in results), Counter[str]())
    turns = sum(each.turns for each in results) / len(results)
    print(f"Battles: {len(results)}, {turns:.2f} turns on average")
    print("Won:", ", ".join(f"{who} {n / len(results):.1%}" for who, n in winners.most_common()))
    print("Happened:", ", ".join(f"{kind} {count}" for kind, count in happened.most_common()))

    battles = listed((each.seed, each.digest) for each in results)
    print("Fingerprint:", fingerprint_of(battles))
    if arguments.action == "save":
        arguments.file.write_text(battles, encoding="utf-8", newline="\n")
        return 0
    before = dict(line.split() for line in arguments.file.read_text(encoding="utf-8").splitlines())
    different = [each for each in results if before.get(str(each.seed)) != each.digest]
    print(f"Different: {len(different)} of {len(results)}")
    for each in different:
        print(f"  Seed {each.seed}, {each.name}")
    return 1 if different else 0


if __name__ == "__main__":
    sys.exit(main())
