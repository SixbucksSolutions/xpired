"""Battles that the Rust engine plays as well, so that one test of a rule covers both engines.

A test plays its battles in Python, and says there what has to happen. When it is over, the Rust
engine gets the same setups and the same orders, refused ones included, and has to give the same
events to everybody. So a rule needs only one test, and the engines cannot drift apart in it.
"""

import json
from collections.abc import Callable, Generator, Sequence
from contextlib import contextmanager
from functools import cache
from typing import Any, NamedTuple, NoReturn, override

from rust_engine import DisagreementError, Program, RustEngine, save, text
from xpired.battle import Battle, IllegalOrderError
from xpired.events import BattleStarted, Event, Order


class _Given(NamedTuple):
    """An order, and why it was refused if it was."""

    order: Order
    why: str
    refused: str | None


class Twin(Battle):
    """A battle that remembers every order, to be played again in Rust."""

    def __init__(self, setup: BattleStarted) -> None:
        super().__init__(setup)
        self.given: list[_Given] = []
        _played.append(self)

    @override
    def submit(self, order: Order, why: str = "") -> list[Event]:
        try:
            events = super().submit(order, why)
        except IllegalOrderError as error:
            self.given.append(_Given(order, why, str(error)))
            raise
        self.given.append(_Given(order, why, None))
        return events


# The battles of the tests that are running, apart from those that Rust cannot follow.
_played: list[Twin] = []


def without_rust(battle: Battle) -> None:
    """Leave out a battle that a test changes by hand, because no order does the same in Rust."""
    _played[:] = [each for each in _played if each is not battle]


@contextmanager
def both_engines(rust: Callable[[], Program] | None) -> Generator[None]:
    """Play every battle that starts in here again in Rust at the end."""
    before = len(_played)
    yield
    battles = _played[before:]
    del _played[before:]
    if rust:
        for battle in battles:
            _play_again(rust(), battle)


@cache
def rust_engine() -> Program:
    """Return the Rust engine, which is built and started only once."""
    return RustEngine()


def _play_again(rust: Program, battle: Twin) -> None:
    questions: list[dict[str, Any]] = [{"ask": "start_battle", "setup": battle.setup}]
    learned: dict[str, list[object]] = {"events": [], "soldiers": [], "aliens": []}

    def ask() -> None:
        answer = json.loads(rust.ask(questions[-1]))
        if "events" not in answer:
            _disagree(questions, "Something happens", answer)
        for who, events in learned.items():
            events.extend(answer[who])

    ask()
    for order, why, refused in battle.given:
        questions.append({"ask": "submit", "order": order, "why": why})
        if refused is None:
            ask()
            continue
        answer = json.loads(rust.ask(questions[-1]))
        if answer != {"refused": refused}:
            _disagree(questions, {"refused": refused}, answer)
    for who, events in (("events", battle.events), *battle.known.items()):
        expected = json.loads(text(events))
        if expected != learned[who]:
            _disagree(questions, expected, learned[who])


def _disagree(questions: Sequence[object], python: object, rust: object) -> NoReturn:
    file = save("a test", questions, python, rust)
    raise DisagreementError(f"The Rust engine disagrees with this test. Saved in {file}")
