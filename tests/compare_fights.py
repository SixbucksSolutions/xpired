r"""Play the same battles in both sim engines, and print where they disagree.

    uv run python tests/compare_fights.py --short
    uv run python tests/compare_fights.py --long

`check.py` runs the short list, which takes about a minute on 8 processors. The long list has ten
times as many battles. It MUST pass before a change to a sim engine is merged (ADR0003). Both have
the same battles every time, with seeds from 0 to 2^256 - 1, and the long list has all of the short
one. For other battles, such as a first look at a new rule, say which:

    uv run python tests/compare_fights.py --first 50000 --seeds 100 --rough 1000 --whole 50

`--python-only` plays everything without Rust, to find out what comes up. To see that a mistake is
found, compare the sim engine in Python with a copy that has a piece of its code changed:

    uv run python tests/compare_fights.py --rough 100 \
        --mistake battle.py "unit.ammo -= 1" "unit.ammo -= 2"

After the start and after every order, both sim engines have to give the same new events, the same
news for each side and the same choices. The whole state, what a grenade would do and what each kind
of bot would order are compared after every sixth order on generated maps, and after every order on
small ones. In the end, bots play every battle until it is over. `--whole` adds battles that each
sim engine makes from the seed, that only bots play, and that are compared as a whole.

A seed stands for the battle that a new game with it starts, and two on other land with other
numbers. The rough battles are small and random. Every run also has battles that are written by hand
for what is rare, and a few with huge numbers. The comparison fails when something that matters
never came up.

Every run also tries setups that have something wrong, and setups with odd numbers in the place of
others. Both sim engines have to refuse the same ones.

The written rules in docs/rules.md decide which sim engine is wrong. A battle in which they disagree
is made as short as it easily gets and saved in engine/target/disagreements. Once "expected" has
the right answer in it, the file can move to engine/tests/saved, where `cargo test` asks the same
questions again.
"""

import argparse
import json
import sys
import time
from collections.abc import Callable, Iterable, Iterator, Sequence
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import replace
from functools import partial
from itertools import batched, chain
from typing import Any, Literal, NamedTuple, cast

from battle_answers import PLAYERS, TEMPERS, BattleAnswers, answer_line, python_program
from bot_counts import CountingBot
from fight_counts import (
    COVERED,
    CountingBattle,
    count,
    count_blast,
    count_choices,
    count_refusal,
)
from fight_orders import chance, pick, random_order, random_reason, strange_order
from fight_setups import generated_setups, rough_setup
from odd_setups import Json, bad_setups, extreme_setups, setups_with_odd_numbers
from rare_fights import Refused, rare_fights
from rust_engine import Program, RustEngine, save, text, verdict
from seeds import WHERE_BYTES_END, seeds_for
from xpired import codec
from xpired.battle import Battle, IllegalOrderError
from xpired.bots import Bot
from xpired.dice import Dice
from xpired.events import BattleStarted, EndTurn, Order, OrderGiven, ThrowGrenade
from xpired.games import Blast, UnitChoices
from xpired.map_data import MapData, Structure
from xpired.scenario import new_battle

# After this many orders, bots play the battle to its end. With random ones, that would take long.
MOST_ORDERS = 120
MOST_ORDERS_ON_ROUGH_LAND = 40
ORDERS_AFTER_A_SCRIPT = 8
ORDERS_WITH_HUGE_NUMBERS = 12
# On generated maps, the state, a grenade and the orders of bots are compared this seldom.
EVERY = 6
MOST_FAILURES = 20
SHORTEN_SECONDS = 20.0

type Question = dict[str, Any]
type Script = Sequence[Order | Refused]
type Given = tuple[Order, str]


class Difference(NamedTuple):
    question: Question
    python: str
    rust: str


class DifferenceError(Exception):
    def __init__(self, difference: Difference) -> None:
        super().__init__()
        self.difference = difference


class Duel:
    """One battle that both sim engines play at the same time.

    A test usually says what the right result is. For thousands of random battles, nobody can write
    that down. But we have two programs for the same rules, written separately, and those rarely
    make the same mistake. So both get the same orders and questions, and their answers have to be
    the same text, letter for letter. If they are not, at least one of the two is wrong (ADR0003).

    The sim engine in Python runs in this program. The one in Rust is a program of its own, and
    `Program.ask` talks to it. Without it, only Python plays.
    """

    def __init__(
        self, rust: Program | None, setup: BattleStarted, *, counting: bool = True
    ) -> None:
        self._rust = rust
        engine, bot = (CountingBattle, CountingBot) if counting else (Battle, Bot)
        self._python = BattleAnswers(engine, bot)
        self.setup = setup
        # The orders so far that were allowed. No other one changes a battle.
        self.given: list[Given] = []
        # The orders of the bots that played the battle to its end.
        self.played: list[Given] = []
        self._compare({"ask": "start_battle", "setup": setup}, self._python.start(setup))

    @property
    def battle(self) -> Battle:
        return self._python.battle

    def _compare(self, question: Question, expected: object) -> None:
        if self._rust is None:
            return
        found, python = self._rust.ask(question), text(expected)
        if found != python:
            raise DifferenceError(Difference(question, python, found))

    def submit(self, order: Order, why: str = "") -> bool:
        """Give an order that may not be allowed, and say whether it was.

        Before a throw, both sim engines say what it would do. `CountingBattle` then checks that it
        does just that.
        """
        if isinstance(order, ThrowGrenade):
            self.blast(order)
        answer = self._python.submit(order, why)
        self._compare({"ask": "submit", "order": order, "why": why}, answer)
        if "refused" in answer:
            return False
        self.given.append((order, why))
        return True

    def choices(self) -> list[UnitChoices]:
        choices = self._python.choices()
        self._compare({"ask": "choices"}, choices)
        return choices

    def blast(self, throw: ThrowGrenade) -> Blast | None:
        answer = self._python.blast(throw)
        self._compare({"ask": "blast", "order": throw}, answer)
        return answer if isinstance(answer, Blast) else None

    def state(self) -> None:
        if self._rust:
            self._compare({"ask": "state"}, self._python.state())

    def bot_order(self, temper: str) -> Given:
        """Ask what a bot would do. Bots have to follow the rules like everybody else."""
        answer = self._python.bot_order(temper)
        self._compare({"ask": "bot_order", "temper": temper}, answer)
        order, why = cast("Given", tuple(answer.values()))
        try:
            self.battle.check(order)
        except IllegalOrderError as error:
            raise ValueError(f"A {temper} bot gave the order {order}, but: {error}") from error
        return order, why

    def new_battle(self, seed: int) -> None:
        """Ask how the battle for a seed starts, which has to be how this one did."""
        self._compare({"ask": "new_battle", "seed": str(seed)}, self.setup)

    def play(self) -> None:
        first = len(self.battle.events)
        answer = self._python.play()
        events = self.battle.events[first:]
        self.played = [(each.order, each.why) for each in events if isinstance(each, OrderGiven)]
        self._compare({"ask": "play"}, answer)

    def ask_again(self, question: Question) -> None:
        """Ask the question that showed a difference once more, after its battle was played again.

        That already compared the setup and the choices, so for those it compares only the state.
        """
        match question["ask"]:
            case "submit":
                self.submit(question["order"], question["why"])
            case "blast":
                self.blast(question["order"])
            case "bot_order" if not self.battle.ended:
                self.bot_order(question["temper"])
            case "play":
                self.play()
            case "new_battle":
                self.new_battle(int(question["seed"]))
            case _:
                self.state()


# Somebody who gets the dice, the battle and all choices, and says what to do next.
type Player = Callable[[Dice, Duel, Sequence[UnitChoices]], Given]


def _at_random(dice: Dice, duel: Duel, choices: Sequence[UnitChoices]) -> Given:
    return random_order(dice, duel.battle, choices), random_reason(dice)


def _bots(random_percent: int) -> Player:
    """Let bots play both sides, with a random order now and then."""

    def play(dice: Dice, duel: Duel, choices: Sequence[UnitChoices]) -> Given:
        if chance(dice, random_percent):
            return _at_random(dice, duel, choices)
        return duel.bot_order(PLAYERS[duel.battle.active])

    return play


def _follow(duel: Duel, dice: Dice, orders: Script) -> None:
    for order in orders:
        _look_around(duel, dice, everything=True)
        if isinstance(order, Refused):
            if not _refuse(duel, order.order):
                raise ValueError(f"A script expects that this is not allowed: {order}")
        elif not duel.submit(order, "As written"):
            raise ValueError(f"A script has an order that is not allowed: {order}")


def _play(duel: Duel, dice: Dice, player: Player, most: int, *, every: int = 1) -> None:
    """Play on for a while and ask everything else after every so many orders.

    Then bots play the battle to its end, from wherever these orders have led.
    """
    for number in range(most):
        choices = _look_around(duel, dice, everything=number % every == 0)
        if duel.battle.ended:
            break
        order, why = player(dice, duel, choices)
        if not duel.submit(order, why):
            raise ValueError(f"A player gave an order that is not allowed: {order}, {why}")
    if not duel.battle.ended:
        _look_around(duel, dice, everything=True)
        duel.play()
    _look_around(duel, dice, everything=True)


def _look_around(duel: Duel, dice: Dice, *, everything: bool) -> Sequence[UnitChoices]:
    """Ask what can be done now and about some grenades, and give orders that are refused."""
    choices = duel.choices()
    count_choices(duel.battle, choices)
    _refuse(duel, strange_order(dice, duel.battle))
    if everything:
        duel.state()
        if not duel.battle.ended:
            for temper in TEMPERS:
                duel.bot_order(temper)
        for _ in range(2):
            _refuse(duel, strange_order(dice, duel.battle))
        throwers = [unit for unit in choices if unit.throws]
        if throwers:
            unit = pick(dice, throwers)
            _preview(duel, ThrowGrenade(unit.unit, pick(dice, unit.throws)))
        if duel.battle.ended:
            _refuse(duel, EndTurn())
        duel.state()
    return choices


def _preview(duel: Duel, throw: ThrowGrenade) -> None:
    blast = duel.blast(throw)
    if blast:
        count_blast(duel.battle, throw, blast)


def _refuse(duel: Duel, order: Order) -> bool:
    """Give an order only if it is not allowed, and say whether that was so.

    Any other order would change the battle.
    """
    battle = duel.battle
    try:
        battle.check(order)
    except IllegalOrderError as error:
        duel.submit(order)
        count_refusal(battle, order, str(error))
        if isinstance(order, ThrowGrenade):
            count("Refused to say what a throw would do")
        return True
    return False


class _Case(NamedTuple):
    """A battle that leads to a difference, with the orders before the question that shows it."""

    setup: BattleStarted
    orders: list[Given]
    found: Difference
    # What bots ordered after that, when the question was how they would play on.
    played: Sequence[Given] = ()


def _try(rust: Program, setup: BattleStarted, orders: list[Given], last: Question) -> _Case | None:
    """Play a battle again up to the first difference, or return None if there is none.

    Orders that are not allowed any more are left out.
    """
    duel: Duel | None = None
    about_bots = last["ask"] in {"bot_order", "play"}

    def look(duel: Duel) -> None:
        duel.choices()
        duel.state()
        if about_bots and not duel.battle.ended:
            for temper in TEMPERS:
                duel.bot_order(temper)

    try:
        duel = Duel(rust, setup, counting=False)
        for order, why in orders:
            look(duel)
            duel.submit(order, why)
        look(duel)
        duel.ask_again(last)
    except DifferenceError as error:
        return _Case(setup, duel.given if duel else [], error.difference)
    # Too much was taken away for this to be a battle.
    except ValueError, LookupError:
        return None
    return None


def _without_loose_ends(data: MapData) -> MapData:
    """Leave out what belongs to tiles and obstacles that are not there. No setup may have it."""
    tiles = {tile.position for tile in data.tiles}
    obstacles = {
        each.id: each
        for each in data.obstacles
        if tiles.issuperset(each.tiles) and (each.swings_into is None or each.swings_into in tiles)
    }

    def rest_of(building: Structure) -> Structure:
        supports = tuple(each for each in building.supports if each in obstacles)
        return replace(
            building,
            tiles=tuple(tile for tile in building.tiles if tile in tiles),
            obstacles=tuple(each for each in building.obstacles if each in obstacles),
            # No rule reads these numbers, which may not fit any more.
            links=(),
            supports=supports,
            needs=min(building.needs, len(supports)),
        )

    return replace(
        data,
        obstacles=tuple(obstacles.values()),
        links=tuple(link for link in data.links if tiles.issuperset((link.a, link.b))),
        structures=tuple(map(rest_of, data.structures)),
    )


def _is_error(found: Difference) -> bool:
    return found.rust.startswith('{"error":')


def _shorten(rust: Program, case: _Case) -> _Case:
    """Leave out whatever is not needed to show the disagreement.

    A battle that was found at random can have a hundred orders and hundreds of tiles. Hardly any of
    them matter, and nobody could see among them what is wrong. This takes something away, plays the
    rest, and keeps it that way if the sim engines still disagree. It would take long to try that
    with every single tile. So it starts with one half of them, goes on to quarters, and ends with
    one at a time. This is a simple kind of delta debugging
    (https://en.wikipedia.org/wiki/Delta_debugging). Say that of 8 orders, only 3 and 6 matter:

        Without 1 2 3 4, or 5 6 7 8    They agree, so everything stays
        Without 1 2                    They disagree, and 3 4 5 6 7 8 are left
        Without 3 4, or 5 6            They agree
        Without 7 8                    They disagree, and 3 4 5 6 are left
        Without 4, then without 5      They disagree, and 3 6 are left

    It does this with the orders, the units, each part of the map, and the orders once more, because
    fewer may be needed on what is left of the map. There can be a shorter battle that this does not
    find.
    """
    until = time.monotonic() + SHORTEN_SECONDS
    was_refused = _is_error(case.found)

    def leave_out[T](parts: list[T], change: Callable[[list[T]], _Case]) -> None:
        nonlocal case
        size = len(parts)
        while size:
            size //= 2
            start = 0
            while size and start < len(parts) and time.monotonic() < until:
                fewer = parts[:start] + parts[start + size :]
                setup, orders, found, _ = change(fewer)
                shorter = _try(rust, setup, orders, found.question)
                # An error from Rust where it gave an answer before, or the other way around, is not
                # the disagreement to shorten.
                if shorter and _is_error(shorter.found) == was_refused:
                    # What comes next is now at `start`, so that does not move.
                    case, parts = shorter, fewer
                else:
                    start += size

    leave_out(case.orders, lambda orders: case._replace(orders=orders))
    leave_out(
        list(case.setup.units),
        lambda units: case._replace(setup=replace(case.setup, units=tuple(units))),
    )
    for name in ("structures", "links", "tiles", "obstacles"):

        def change(parts: list[Any], name: str = name) -> _Case:
            data = _without_loose_ends(replace(case.setup.map, **{name: tuple(parts)}))
            return case._replace(setup=replace(case.setup, map=data))

        leave_out(list(getattr(case.setup.map, name)), change)
    leave_out(case.orders, lambda orders: case._replace(orders=orders))
    return case


def _first_difference(python: object, rust: object, at: str = "") -> str:
    left, right = python, rust
    if isinstance(python, dict) and isinstance(rust, dict):
        ours, theirs = cast("dict[str, object]", python), cast("dict[str, object]", rust)
        for key in ours:
            if key in theirs and ours[key] != theirs[key]:
                return _first_difference(ours[key], theirs[key], f"{at}.{key}")
    if isinstance(python, list) and isinstance(rust, list):
        ours, theirs = cast("list[object]", python), cast("list[object]", rust)
        for index, (our, their) in enumerate(zip(ours, theirs, strict=False)):
            if our != their:
                return _first_difference(our, their, f"{at}[{index}]")
        shorter = min(len(ours), len(theirs))
        at, left, right = f"{at}[{shorter}:]", ours[shorter:], theirs[shorter:]
    where = at.removeprefix(".") or "The whole answer"
    return f"{where}\n    Python: {text(left):.600}\n    Rust:   {text(right):.600}"


def _report(rust: Program, name: str, first: _Case) -> str:
    # The orders of the bots are given one by one here, to find the first one after which the sim
    # engines differ. If there is none, the disagreement stays as it was found.
    orders = [*first.orders, *first.played]
    case = _shorten(rust, _try(rust, first.setup, orders, first.found.question) or first)
    question = case.found.question
    questions = [
        {"ask": "start_battle", "setup": case.setup},
        *({"ask": "submit", "order": order, "why": why} for order, why in case.orders),
    ]
    if question["ask"] != "start_battle":
        questions.append(question)
    python, rust_answer = json.loads(case.found.python), json.loads(case.found.rust)
    file = save(name, questions, python, rust_answer)
    data = case.setup.map
    asked = {key: value for key, value in question.items() if key != "setup"}
    return (
        f"{name}: the engines disagree after {len(orders)} orders.\n"
        f"  Shortened to {len(case.orders)} orders, {len(case.setup.units)} units, "
        f"{len(data.tiles)} tiles and {len(data.obstacles)} obstacles\n"
        f"  Question: {text(asked):.600}\n"
        f"  First difference: {_first_difference(python, rust_answer)}\n  Saved in {file}"
    )


# A name, how the battle starts, and a function that plays it and asks questions on the way.
type Fight = tuple[str, BattleStarted, Callable[[Duel], None]]


def generated_fights(seeds: Iterable[int]) -> Iterator[Fight]:
    for seed in seeds:
        for number, (land, setup) in enumerate(generated_setups(seed)):
            dice = Dice(seed, "map")
            # Random orders on two of the three lands, and bots on the other one. With every other
            # seed, a quarter of the orders there is random too.
            player = _bots(0 if seed % 2 else 25) if number == seed % 3 else _at_random
            yield (
                f"Seed {seed} {land}",
                setup,
                partial(_play, dice=dice, player=player, most=MOST_ORDERS, every=EVERY),
            )


def rough_fights(numbers: Iterable[int]) -> Iterator[Fight]:
    for number in numbers:
        dice = Dice(number, "map")
        setup = rough_setup(dice)
        player = _bots(30) if number % 4 == 0 else _at_random
        most = MOST_ORDERS_ON_ROUGH_LAND
        yield f"Rough {number}", setup, partial(_play, dice=dice, player=player, most=most)


def whole_fights(seeds: Iterable[int]) -> Iterator[Fight]:
    """Make and play the battles for many seeds, and ask only once what happened."""
    for seed in seeds:
        # `seed=seed` keeps the seed that it is now. A function reads a variable from outside only
        # when it runs, and by then the loop may have gone on.
        def play(duel: Duel, seed: int = seed) -> None:
            duel.new_battle(seed)
            duel.play()

        yield f"Whole seed {seed}", new_battle(seed), play


def extreme_fights() -> Iterator[Fight]:
    """Play a few battles with huge numbers, whose sums still have to fit."""
    for number, (name, setup) in enumerate(extreme_setups()):
        play = partial(
            _play, dice=Dice(number, "map"), player=_at_random, most=ORDERS_WITH_HUGE_NUMBERS
        )
        yield f"Extreme {name}", setup, play


def scripted_fights() -> Iterator[Fight]:
    for number, (name, setup, orders) in enumerate(rare_fights()):

        def play(duel: Duel, seed: int = number, orders: Script = orders) -> None:
            dice = Dice(seed, "map")
            _follow(duel, dice, orders)
            _play(duel, dice, _at_random, ORDERS_AFTER_A_SCRIPT)

        yield f"Rare {name}", setup, play


def compare(rust: Program | None, fights: Iterable[Fight], most: int = MOST_FAILURES) -> int:
    """Play battles, print where the sim engines disagree and return how often they did.

    It gives up when that happens too often, because then the reason is likely the same every time.
    """
    failed = 0
    for name, setup, play in fights:
        duel: Duel | None = None
        try:
            duel = Duel(rust, setup)
            play(duel)
        except DifferenceError as error:
            if rust is None:
                raise
            case = _Case(setup, [], error.difference)
            if duel:
                case = case._replace(orders=duel.given, played=duel.played)
            print(_report(rust, name, case), flush=True)
            failed += 1
            if failed == most:
                break
    return failed


def compare_odd_setups(rust: Program | None) -> int:
    """Return how often only one sim engine refuses a setup. Why they do is not compared."""
    failed = 0
    for what, setup in bad_setups():
        if not _refuses(answer_line(BattleAnswers(), _start(codec.encode(setup)))):
            raise ValueError(f"The Python engine accepts {what}.")
        count("A setup was refused")
        failed += rust is not None and not _is_same_start(rust, what, codec.encode(setup))
    for what, setup in setups_with_odd_numbers():
        failed += not _is_same_start(rust, what, setup)
    return failed


def _start(setup: Json) -> Question:
    return {"ask": "start_battle", "setup": setup}


def _refuses(answer: str) -> bool:
    return answer.startswith('{"error":')


def _is_same_start(rust: Program | None, what: str, setup: Json) -> bool:
    """Say whether both sim engines refuse a setup, or start the same battle with it."""
    python = answer_line(BattleAnswers(), _start(setup))
    count("A setup with an odd number was refused", _refuses(python))
    count("A setup with an odd number was accepted", not _refuses(python))
    answer = rust.ask(_start(setup)) if rust else python
    if answer == python or (_refuses(answer) and _refuses(python)):
        return True
    print(f"The engines disagree about a setup with {what}.")
    print(f"  Python: {python:.300}\n  Rust:   {answer:.300}", flush=True)
    return False


type Kind = Literal["rough", "seeds", "whole"]
type Mistake = tuple[str, str, str]


class Part(NamedTuple):
    kind: Kind
    seeds: tuple[int, ...]


# How many seeds of each kind are in the short list. The long one has ten times as many steps from
# one seed to the next, so that it has all of these.
#
# Be careful with other numbers. What is left of a seed divided by 2, 3 or 4 chooses the land and
# who plays, and with some numbers of seeds that is nearly always the same: 16 of 17 are odd.
SHORT: dict[Kind, int] = {"rough": 4001, "seeds": 22, "whole": 801}
LONG: dict[Kind, int] = {kind: 10 * (many - 1) + 1 for kind, many in SHORT.items()}
# How many of them one process plays before it gets others, which takes some seconds.
AT_A_TIME: dict[Kind, int] = {"rough": 100, "seeds": 1, "whole": 20}
# Every generated battle in which the sim engines ever disagreed goes here, so that the short list
# has it from then on. For rough battle 123, that is Part("rough", (123,)). The two with
# `WHERE_BYTES_END` are there for seeds of every length.
KEPT: tuple[Part, ...] = (Part("rough", WHERE_BYTES_END), Part("whole", WHERE_BYTES_END))


def parts_of(many: dict[Kind, int], first: int | None = None) -> Iterator[Part]:
    for kind, count_of_kind in many.items():
        for seeds in batched(seeds_for(count_of_kind, first), AT_A_TIME[kind], strict=False):
            yield Part(kind, seeds)


def _program(mistake: Mistake | None, *, python_only: bool) -> Program | None:
    if mistake is not None:
        return python_program(*mistake)
    return None if python_only else RustEngine()


def play_part(
    part: Part | None, mistake: Mistake | None, *, python_only: bool
) -> tuple[int, dict[str, int]]:
    """Compare some battles, and return how often the sim engines disagreed and what came up.

    Without a part, these are the odd setups, the battles that are written by hand and those with
    huge numbers.
    """
    # A process plays one part after another, and has already told what came up in those before.
    for what in COVERED:
        COVERED[what] = 0
    rust = _program(mistake, python_only=python_only)
    try:
        if part is None:
            fights = chain(scripted_fights(), extreme_fights())
            failed = compare_odd_setups(rust) + compare(rust, fights)
        else:
            play = {"rough": rough_fights, "seeds": generated_fights, "whole": whole_fights}
            failed = compare(rust, play[part.kind](part.seeds))
    finally:
        if rust:
            rust.stop()
    return failed, dict(COVERED)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    lists = parser.add_mutually_exclusive_group()
    lists.add_argument("--short", action="store_true", help="play the list that check.py plays")
    lists.add_argument("--long", action="store_true", help="play ten times as many")
    parser.add_argument("--first", type=int, help="the first seed, or the whole range if left out")
    parser.add_argument("--seeds", type=int, default=0, help="how many seeds to compare")
    parser.add_argument("--rough", type=int, default=0, help="how many small random battles")
    parser.add_argument("--whole", type=int, default=0, help="how many seeds bots play to the end")
    parser.add_argument("--python-only", action="store_true", help="play without the Rust engine")
    parser.add_argument(
        "--mistake",
        nargs=3,
        metavar=("FILE", "RIGHT", "WRONG"),
        help="compare with a Python engine in which this code in src/xpired is wrong",
    )
    options = parser.parse_args()
    if options.short or options.long:
        parts = [*KEPT, *parts_of(LONG if options.long else SHORT)]
    else:
        many = {"rough": options.rough, "seeds": options.seeds, "whole": options.whole}
        parts = [*parts_of(cast("dict[Kind, int]", many), options.first)]
    mistake = options.mistake and cast("Mistake", tuple(options.mistake))
    failed = 0
    covered = dict.fromkeys(COVERED, 0)
    with ProcessPoolExecutor() as pool:
        running = [
            pool.submit(play_part, part, mistake, python_only=options.python_only)
            for part in (None, *parts)
        ]
        for done in as_completed(running):
            disagreements, came_up = done.result()
            failed += disagreements
            for what, times in came_up.items():
                covered[what] += times
            if failed >= MOST_FAILURES:
                pool.shutdown(cancel_futures=True)
                break
    for what, times in covered.items():
        print(f"{what}: {times}")
    missing = [what for what, times in covered.items() if not times]
    if missing:
        print("This compared too little, because these never came up:")
        print("\n".join(f"  {what}" for what in missing))
    print(verdict(failed))
    sys.exit(failed > 0 or bool(missing))


if __name__ == "__main__":
    main()
