"""The program that measures the Python engine, as `engine/src/bin/speed_answers.rs` does for Rust.

`compare_speed.py` asks both the same questions. The clock runs only while the engine works, and
not while a question or an answer is on its way.
"""

import json
import sys
from collections import defaultdict
from collections.abc import Callable
from time import perf_counter_ns
from typing import Any

from battle_answers import PLAYERS, TEMPERS
from xpired import codec
from xpired.battle import Battle, replay
from xpired.bots import Bot
from xpired.dice import seed_from_text
from xpired.events import BattleStarted, Event, OrderGiven
from xpired.games import UnitChoices, choices_for
from xpired.scenario import new_battle


class Clock:
    """Keeps how many nanoseconds each kind of work took, every time it was done."""

    def __init__(self) -> None:
        self.times: defaultdict[str, list[int]] = defaultdict(list)

    def time[T](self, name: str, work: Callable[[], T]) -> T:
        start = perf_counter_ns()
        result = work()
        self.times[name].append(perf_counter_ns() - start)
        return result


def answer(question: dict[str, Any]) -> dict[str, object]:
    """Do what is asked, and return how long it took and the recording that came out."""
    clock = Clock()
    match question["ask"]:
        case "map":
            setup = clock.time("map", lambda: new_battle(seed_from_text(question["seed"])))
            recording = codec.to_lines([setup])
        case "play":
            recording = _play(clock, _setup(codec.from_lines(question["recording"])))
        case "replay":
            events = clock.time("read", lambda: codec.from_lines(question["recording"]))
            recording = codec.to_lines(clock.time("replay", lambda: replay(events)).events)
        case "orders":
            recording = _give_orders(clock, codec.from_lines(question["recording"]))
        case "load":
            battle, _ = clock.time("load", lambda: _load(question["recording"]))
            recording = codec.to_lines(battle.events)
        case unknown:
            raise ValueError(f"There is no question {unknown!r}.")
    return {"times": clock.times, "recording": recording}


def _setup(events: list[Event]) -> BattleStarted:
    if not events or not isinstance(events[0], BattleStarted):
        raise ValueError("A battle starts with a setup.")
    return events[0]


def _play(clock: Clock, setup: BattleStarted) -> str:
    battle = clock.time("start", lambda: Battle(setup))

    def play() -> None:
        bots = {side: Bot(setup, side, TEMPERS[temper]) for side, temper in PLAYERS.items()}
        while not battle.ended:
            bots[battle.active].give_order(battle)

    clock.time("play", play)
    return clock.time("write", lambda: codec.to_lines(battle.events))


def _give_orders(clock: Clock, events: list[Event]) -> str:
    """Give the recorded orders again, and list after each one what can be done next."""
    battle = Battle(_setup(events))

    def give(given: OrderGiven) -> list[UnitChoices]:
        battle.submit(given.order, given.why)
        return _choices(battle)

    for event in events:
        if isinstance(event, OrderGiven):
            clock.time("orders", lambda given=event: give(given))
    return codec.to_lines(battle.events)


def _load(recording: str) -> tuple[Battle, list[UnitChoices]]:
    battle = replay(codec.from_lines(recording))
    return battle, _choices(battle)


def _choices(battle: Battle) -> list[UnitChoices]:
    if battle.ended:
        return []
    return [choices_for(battle, unit) for unit in battle.living(battle.active)]


def main() -> None:
    for line in sys.stdin.buffer:
        try:
            result = answer(json.loads(line))
        except (ValueError, LookupError) as error:
            result = {"error": str(error)}
        sys.stdout.buffer.write(f"{json.dumps(result)}\n".encode())
        sys.stdout.buffer.flush()


if __name__ == "__main__":
    main()
