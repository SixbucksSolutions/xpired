"""Fight battles, serve the browser game, check recordings and write files made from the code."""

import argparse
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from xpired import codec, game_data, server, typescript
from xpired.battle import first_difference, replay
from xpired.bots import play
from xpired.dice import seed_from_text
from xpired.events import SIDES, BattleEnded
from xpired.scenario import new_battle

RECORDINGS = Path("recordings")
SAVES = Path("saves")
VIEWER_TYPES = Path("viewer/src/events.ts")
ENGINE_DATA = Path("engine/data/game.json")


def describe(ended: BattleEnded) -> str:
    winner = f"The {ended.winner} won" if ended.winner else "Nobody won"
    reason = "by elimination" if ended.reason == "eliminated" else "at the turn limit"
    return f"{winner} {reason} in turn {ended.turn}."


def run_battle(seed: int, out: Path | None) -> int:
    battle = play(new_battle(seed))
    path = out or RECORDINGS / f"battle-{seed}.jsonl"
    codec.save(path, battle.events)
    if battle.ended:
        print(describe(battle.ended))
    print(f"Saved {len(battle.events)} events to {path}")
    return 0


def _result(seed: int) -> tuple[str, int, int, int]:
    """Fight a battle. Return who won, the last turn, and how many soldiers and aliens are left."""
    battle = play(new_battle(seed))
    soldiers, aliens = (len(battle.living(side)) for side in SIDES)
    winner = battle.ended.winner if battle.ended else None
    return winner or "nobody", battle.turn, soldiers, aliens


def run_batch(count: int, first_seed: int) -> int:
    seeds = range(first_seed, first_seed + count)
    # Several processes and not threads, because only one thread of a Python program runs Python
    # code at a time. Each process gets 8 seeds at once, and the results come back in the order of
    # the seeds.
    with ProcessPoolExecutor() as pool:
        results = list(pool.map(_result, seeds, chunksize=8))
    winners = Counter(winner for winner, *_ in results)
    print(f"Battles: {count}, seeds {seeds.start} to {seeds.stop - 1}")
    for name in (*SIDES, "nobody"):
        print(f"{name.capitalize()} won: {winners[name]} ({winners[name] / count:.0%})")
    print(f"Average length: {sum(turns for _, turns, _, _ in results) / count:.1f} turns")
    print(f"Soldiers left, on average: {sum(left for *_, left, _ in results) / count:.1f}")
    return 0


def verify(path: Path) -> int:
    """Play the orders of a recording again, and say whether the same events come out."""
    try:
        recorded = codec.load(path)
        replayed = replay(recorded).events
    except (OSError, ValueError) as error:
        print(f"Cannot replay {path}: {error}", file=sys.stderr)
        return 1
    index = first_difference(recorded, replayed)
    if index is not None:
        print(f"The replay differs from the recording at line {index + 1}.")
        return 1
    print(f"The replay matches all {len(recorded)} events.")
    return 0


def write(path: Path, text: str) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    print(f"Wrote {path}")
    return 0


def seed_argument(text: str) -> int:
    try:
        return seed_from_text(text)
    except ValueError as error:
        raise argparse.ArgumentTypeError(str(error)) from error


def count_argument(text: str) -> int:
    count = int(text)
    if count < 1:
        raise argparse.ArgumentTypeError("The count must be at least 1.")
    return count


def main() -> int:
    parser = argparse.ArgumentParser(prog="xpired", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    battle = commands.add_parser("battle", help="Fight one battle and save its recording")
    battle.add_argument("--seed", type=seed_argument, default=1)
    battle.add_argument("--out", type=Path, help="Where to save the recording")

    batch = commands.add_parser("batch", help="Fight many battles and report who won")
    batch.add_argument("--count", type=count_argument, default=200)
    batch.add_argument("--first-seed", type=seed_argument, default=0)

    check = commands.add_parser("verify", help="Replay a recording and compare every event")
    check.add_argument("recording", type=Path)

    serve = commands.add_parser("serve", help="Run the engine for the viewer")
    serve.add_argument("--port", type=int, default=server.DEFAULT_PORT)
    serve.add_argument("--saves", type=Path, default=SAVES, help="Where to keep saved games")

    types = commands.add_parser("types", help="Write the viewer's TypeScript types")
    types.add_argument("--out", type=Path, default=VIEWER_TYPES)

    data = commands.add_parser("data", help="Write the maps and squads for the Rust engine")
    data.add_argument("--out", type=Path, default=ENGINE_DATA)

    arguments = parser.parse_args()
    match arguments.command:
        case "battle":
            return run_battle(arguments.seed, arguments.out)
        case "batch":
            return run_batch(arguments.count, arguments.first_seed)
        case "verify":
            return verify(arguments.recording)
        case "serve":
            return server.serve(arguments.port, arguments.saves)
        case "types":
            return write(arguments.out, typescript.generate())
        case _:
            return write(arguments.out, game_data.generate())
