"""Measure the Python engine and the Rust engine on the same battles, and print how they compare.

    uv run python tests/compare_speed.py
    uv run python tests/compare_speed.py --seeds 600 --processes 4 --save after.json
    uv run python tests/compare_speed.py --compare before.json after.json

All times are in milliseconds. Both engines have to produce the same events in every battle, or the
comparison stops, because the speed of a wrong answer is worth nothing. It does not compare the
choices after each order, which `compare_fights.py` does.

Close other programs first. One engine works at a time, on one battle. With several processes, the
battles from seeds compete for the computer, so compare only runs with the same number of them.
"""

import argparse
import json
import math
import os
import platform
import subprocess
import sys
import time
import tomllib
from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from functools import partial
from importlib.metadata import version
from pathlib import Path
from statistics import mean
from typing import Any, Self

from compare_engines import strip
from rust_engine import ENGINE, DisagreementError, Program, RustEngine
from xpired import codec
from xpired.battle_map import BattleMap
from xpired.events import BattleStarted, UnitSetup
from xpired.map_data import distance_squared
from xpired.rules import HIGHEST_HP
from xpired.scenario import new_battle

PYTHON_PROGRAM = Path(__file__).with_name("speed_answers.py")
SLOWEST = "slowest"
WHOLE = "whole"
MEMORY = "memory"

# The battle that is started in new processes and made larger.
SEED = 32
NEW_PROCESSES = 3
TURNS = 10
# How often a larger battle counts, after a first time that does not.
TIMES = 2

type Engines = Mapping[str, Callable[[], Program]]
# Every time in milliseconds, or the peak memory in MiB, for each kind of work and each engine.
type Times = dict[str, dict[str, list[float]]]
# The times of each case, such as a map of some size, for each part of the comparison.
type Results = dict[str, dict[str, Times]]

ENGINES: Engines = {
    "Python": lambda: Program([sys.executable, PYTHON_PROGRAM]),
    "Rust": lambda: RustEngine("speed_answers"),
}

BATTLES = "Battles from seeds"
NEW = "A new process"

WORK = {
    "map": "Make the map",
    "start": "Start the battle",
    "play": "Two bots play it to the end",
    WHOLE: "All three, from seed to winner",
    "replay": "Replay the recorded orders",
    "read": "Read the recording",
    "write": "Write the recording",
}
WAITS = {
    "load": "Load a battle before its last order",
    "orders": "An order and the choices after it",
    SLOWEST: "The slowest of these in each battle",
}
COLUMNS = {
    "map": "Map",
    "start": "Start",
    "play": "Play",
    "replay": "Replay",
    "read": "Read",
    "write": "Write",
    "load": "Load",
    "orders": "Order",
    SLOWEST: "Slowest",
    MEMORY: "MiB",
}


class Pair:
    """Both engines, which get the same questions one after the other."""

    def __init__(self, engines: Engines) -> None:
        self.times: Times = defaultdict(lambda: defaultdict(list))
        self._programs = {engine: start() for engine, start in engines.items()}

    def __enter__(self) -> Self:
        """Use both programs in a `with` block, so that they also end when something goes wrong."""
        return self

    def __exit__(self, *_: object) -> None:
        """Stop both programs."""
        for program in self._programs.values():
            program.stop()

    def ask(self, ask: str, **details: str | int) -> str:
        """Measure some work in both engines, and return the recording that they agree on."""
        recordings: dict[str, str] = {}
        for engine, program in self._programs.items():
            answer: dict[str, Any] = json.loads(program.ask({"ask": ask, **details}))
            if "times" not in answer:
                raise DisagreementError(f"{engine} could not answer {ask!r}: {answer}")
            recordings[engine] = answer["recording"]
            measured: dict[str, list[int]] = answer["times"]
            if ask == "orders":
                measured[SLOWEST] = [max(measured["orders"])]
            for work, times in measured.items():
                self.times[work][engine] += [each / 1_000_000 for each in times]
        # These run a recording again, which has to give the same one.
        if ask in {"replay", "orders", "load"}:
            recordings["The recording"] = str(details["recording"])
        (first, right), *others = recordings.items()
        for other, recording in others:
            if recording != right:
                difference = _first_difference(first, right, other, recording)
                raise DisagreementError(f"The battles differ after {ask!r}.\n{difference}")
        return right

    def measure(self, start: BattleStarted | int) -> str:
        """Measure everything about one battle, from its setup or its seed, and return it."""
        is_seed = isinstance(start, int)
        setup = self.ask("map", seed=str(start)) if is_seed else codec.to_lines([start])
        recording = self.ask("play", recording=setup)
        self.ask("replay", recording=recording)
        self.ask("orders", recording=recording)
        self.ask("load", recording=until_last_order(recording))
        return recording

    def add_memory(self) -> None:
        for engine, program in self._programs.items():
            peak = program.peak_memory()
            if peak is not None:
                self.times[MEMORY][engine].append(peak / 1024)


def _first_difference(first: str, right: str, other: str, recording: str) -> str:
    rows = right.splitlines(), recording.splitlines()
    pairs = zip(*rows, strict=False)
    same = next((n for n, (a, b) in enumerate(pairs) if a != b), min(map(len, rows)))
    a, b = ((*each, "Nothing")[min(same, len(each))] for each in rows)
    return f"  Event {same}\n  {first}: {a:.300}\n  {other}: {b:.300}"


def until_last_order(recording: str) -> str:
    """Return the save of a battle that has one order to go, because nothing follows its end."""
    before, _, _ = recording.rpartition('{"type":"order_given"')
    return before


def join(parts: Iterable[Times]) -> Times:
    joined: Times = defaultdict(lambda: defaultdict(list))
    for part in parts:
        for work, engines in part.items():
            for engine, times in engines.items():
                joined[work][engine] += times
    return joined


# What is measured


def measure_seeds(engines: Engines, seeds: Iterable[int]) -> Times:
    with Pair(engines) as pair:
        # The first battle in a process is slower, and is measured on its own.
        pair.measure(SEED)
        pair.times.clear()
        for seed in seeds:
            pair.measure(seed)
        for engine in engines:
            parts = (pair.times[work][engine] for work in ("map", "start", "play"))
            pair.times[WHOLE][engine] = [sum(each) for each in zip(*parts, strict=True)]
        pair.add_memory()
        return pair.times


def measure_new_processes(engines: Engines) -> dict[str, Times]:
    """Do the same twice in each new process. Loading has its own, so that nothing prepares it."""
    parts: tuple[list[Times], list[Times]] = ([], [])
    recording = ""

    def play(pair: Pair) -> None:
        nonlocal recording
        recording = pair.ask("play", recording=pair.ask("map", seed=str(SEED)))

    def load(pair: Pair) -> None:
        pair.ask("load", recording=until_last_order(recording))

    for work in (play, load) * NEW_PROCESSES:
        with Pair(engines) as pair:
            for part in parts:
                work(pair)
                part.append(join([pair.times]))
                pair.times.clear()
    return {"The first time": join(parts[0]), "The same again": join(parts[1])}


def measure_growth(engines: Engines, setups: Mapping[str, BattleStarted]) -> dict[str, Times]:
    cases: dict[str, Times] = {}
    for name, setup in setups.items():
        with Pair(engines) as pair:
            pair.measure(setup)
            pair.times.clear()
            for _ in range(TIMES):
                pair.measure(setup)
            pair.add_memory()
            orders = len(next(iter(pair.times["orders"].values()))) // TIMES
            cases[f"{name}, {orders} orders"] = pair.times
    return cases


def growing_battles() -> dict[str, dict[str, BattleStarted]]:
    """Make one thing at a time larger. Nobody can die, so every battle lasts all of its turns."""
    one = more_maps(1)
    maps = {count: more_maps(count) for count in (1, 2, 4, 8)}
    units = [more_units(one, count) for count in (1, 2, 4)]
    turns = [TURNS * count for count in (1, 2, 4, 8)]
    return {
        "Larger maps": {
            f"{count} in a row, {len(setup.map.tiles)} tiles": setup
            for count, setup in maps.items()
        },
        "More units": {f"{len(setup.units)} units": setup for setup in units},
        "Longer battles": {f"{count} turns": replace(one, max_turns=count) for count in turns},
    }


def more_maps(count: int) -> BattleStarted:
    """Set up the same tough squads in the same places, on a map with more to the east of it."""
    setup = new_battle(SEED)
    joined = strip(SEED, count)
    # The strip does not begin at the top.
    down = strip(SEED, 1).height - setup.map.height
    units = tuple(
        replace(each, hp=HIGHEST_HP, position=each.position._replace(y=each.position.y + down))
        for each in setup.units
    )
    return replace(setup, max_turns=TURNS, map=joined, units=units)


def more_units(setup: BattleStarted, times: int) -> BattleStarted:
    """Put copies of everybody on the nearest free tiles of the ground."""
    grid = BattleMap(setup.map, setup.rules)
    free = {tile for tile in grid.tiles if tile.level == 0 and grid.standable(tile)}
    free -= {each.position for each in setup.units}
    units: list[UnitSetup] = list(setup.units)
    for number in range(len(units), len(units) * times):
        original = setup.units[number % len(setup.units)]
        near = min(free, key=lambda at: (distance_squared(original.position, at), at))
        free.remove(near)
        units.append(replace(original, id=number + 1, position=near))
    return replace(setup, units=tuple(units))


# What is printed


def about(seeds: int, processes: int) -> dict[str, str]:
    """Describe what was measured and where, so that a result explains itself."""
    cargo = tomllib.loads((ENGINE / "Cargo.toml").read_text(encoding="utf-8"))
    return {
        "Python engine": f"{version('xpired')} on Python {platform.python_version()}",
        "Rust engine": f"{cargo['package']['version']}, built by {_output_of('rustc', '-V')}",
        "Commit": _output_of("git", "describe", "--always", "--dirty"),
        "Processor": f"{_processor()}, {os.cpu_count()} at once",
        "System": platform.platform(),
        "Battles": f"Seeds 0 to {seeds - 1}, with {processes} at a time",
    }


def _output_of(*command: str) -> str:
    done = subprocess.run(  # noqa: S603  Nothing here comes from outside
        command, cwd=ENGINE, capture_output=True, check=True, encoding="utf-8"
    )
    return done.stdout.strip()


def _processor() -> str:
    name = platform.processor()
    if sys.platform == "linux":
        rows = (row.partition(":") for row in _output_of("lscpu").splitlines())
        name = next((value.strip() for key, _, value in rows if key == "Model name"), name)
    return f"{name} ({platform.machine()})"


def say(line: str = "") -> None:
    print(line, flush=True)


def number(value: float) -> str:
    return f"{value:.0f}" if value >= 1000 else f"{value:.1f}" if value >= 10 else f"{value:.3f}"


def ratio(engines: Mapping[str, list[float]]) -> str:
    """Return how many times as much the first engine needs."""
    python, rust = map(mean, engines.values())
    return f"{python / rust:.1f}"


def print_details(title: str, works: Mapping[str, str], times: Times) -> None:
    say(f"\n{title}")
    engines = list(times[next(iter(works))])
    say(f"{'':38}" + "".join(f"{engine:<28}" for engine in engines) + "Ratio of")
    say(f"{'':36}" + f"{'Average':>9}{'95%':>9}{'Slowest':>9} " * len(engines) + " averages")
    for work, name in works.items():
        cells = "".join(
            f"{number(mean(each)):>9}{number(percentile(each, 95)):>9}{number(max(each)):>9} "
            for each in times[work].values()
        )
        say(f"  {name:<34}{cells}{ratio(times[work]):>9}")


def percentile(times: list[float], percent: int) -> float:
    """Return the lowest time that at least this many percent do not exceed."""
    return sorted(times)[math.ceil(len(times) * percent / 100) - 1]


def print_cases(title: str, cases: Mapping[str, Times]) -> None:
    works = [work for work in COLUMNS if work in next(iter(cases.values()))]
    say(f"\n{title:<14}" + "".join(f"{COLUMNS[work]:>9}" for work in works))
    for name, times in cases.items():
        say(f"  {name}")
        for engine in times[works[0]]:
            cells = (number(mean(times[work][engine])) for work in works)
            say(f"    {engine:<10}" + "".join(f"{cell:>9}" for cell in cells))
        say(f"    {'Ratio':<10}" + "".join(f"{ratio(times[work]):>9}" for work in works))


def print_comparison(before: Path, after: Path) -> None:
    """Print the averages of two saved runs next to each other."""
    old, new = (json.loads(path.read_text(encoding="utf-8")) for path in (before, after))
    for name in new["about"]:
        say(f"{name}: {old['about'][name]}")
        if old["about"][name] != new["about"][name]:
            say(f"{'Now':>{len(name)}}: {new['about'][name]}")
    say("\nAverages in ms, and peak memory in MiB")
    results: Results = new["results"]
    for title, cases in results.items():
        for case, times in cases.items():
            say(f"\n{title}: {case}")
            earlier: Times | None = old["results"].get(title, {}).get(case)
            if earlier is None or _orders(earlier) != _orders(times):
                say("  Not compared, because the battles were not the same.")
                continue
            for work, engines in times.items():
                if work not in earlier:
                    continue
                cells = [
                    f"{engine} {number(mean(earlier[work][engine])):>7} to {number(mean(each)):>7}"
                    f" ({mean(each) / mean(earlier[work][engine]) - 1:+7.1%})"
                    for engine, each in engines.items()
                ]
                say(f"  {work.capitalize():<9}" + "   ".join(cells))


def _orders(times: Times) -> int:
    return len(next(iter(times.get("orders", {"": []}).values())))


def run(seeds: int, processes: int) -> Results:
    with ThreadPoolExecutor(processes) as pool:
        parts = [range(first, seeds, processes) for first in range(min(processes, seeds))]
        times = join(pool.map(partial(measure_seeds, ENGINES), parts))
    print_details("One battle after another, in ms", WORK, times)
    print_details("What a player waits for, in ms", WAITS, times)
    if MEMORY in times:
        peaks = (f"{engine} {number(max(each))} MiB" for engine, each in times[MEMORY].items())
        say(f"\nPeak memory of a process for these battles: {', '.join(peaks)}")
    else:
        say("\nPeak memory is measured on Linux only.")
    results: Results = {BATTLES: {"All": times}, NEW: measure_new_processes(ENGINES)}
    print_cases(NEW, results[NEW])
    say("\nBattles in which nobody can die. Order and Slowest include the choices that follow.")
    for title, setups in growing_battles().items():
        results[title] = measure_growth(ENGINES, setups)
        print_cases(title, results[title])
    return results


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--seeds", type=int, default=100, help="how many seeds to measure")
    parser.add_argument("--processes", type=int, default=1, help="how many battles at a time")
    parser.add_argument("--save", type=Path, metavar="FILE", help="save every time as JSON")
    parser.add_argument(
        "--compare", type=Path, nargs=2, metavar=("BEFORE", "AFTER"), help="compare two saved runs"
    )
    options = parser.parse_args()
    if options.compare:
        print_comparison(*options.compare)
        return
    if min(options.seeds, options.processes) < 1:
        parser.error("There has to be at least one seed and one process.")
    start = time.monotonic()
    described = about(options.seeds, options.processes)
    for name, value in described.items():
        say(f"{name}: {value}")
    try:
        results = run(options.seeds, options.processes)
    except DisagreementError as error:
        sys.exit(f"The engines disagree, so this says nothing about their speed.\n{error}")
    if options.save:
        saved = json.dumps({"about": described, "results": results})
        options.save.write_text(saved + "\n", encoding="utf-8", newline="\n")
    say(f"\nThe engines agree on every battle. This took {time.monotonic() - start:.0f} seconds.")


if __name__ == "__main__":
    main()
