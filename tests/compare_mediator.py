r"""Compare the `SimMediator` with `games.py`, and print where they disagree.

    uv run python tests/compare_mediator.py --short
    uv run python tests/compare_mediator.py --long

`check.py` runs the short list, and the long one has ten times as many generated battles. Both have
the same battles every time. To play one again, or others, say which:

    uv run python tests/compare_mediator.py --first 7 --rough 1 --seeds 1

Python calls the library of the Adapter, as a game in C++ does, so this covers the Adapter too. No
request has a seed. A battle with a known one begins with a save without any orders, which this
program writes.

After every order, both have to say the same about what the soldiers learned, what they can do now
and whether the battle is over. Both have to refuse the same orders in the same words, and nothing
may change then. Each battle is also loaded, taken back to an earlier order and started again. The
comparison fails when something that matters never came up.

`games.py` cannot go back to an earlier order. So this cuts the end off its save, and loads that. It
only lets a person play the soldiers against a hunter. For everything else that she can do, there
are only the tests in Rust: two people, a person who has the aliens, damaged saves and full disks.

When the web page goes, this file goes too, together with the places that name it. `git grep` finds
them. Nothing else needs it.
"""

import argparse
import json
import subprocess
import sys
from collections import Counter
from collections.abc import Iterable, Iterator, Sequence
from concurrent.futures import ProcessPoolExecutor, as_completed
from ctypes import CDLL, POINTER, byref, c_char_p, c_void_p, string_at
from dataclasses import fields
from itertools import batched
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, NamedTuple

from compare_fights import Difference, DifferenceError, first_difference
from fight_orders import chance, pick, random_order, strange_order
from fight_setups import generated_setups, rough_setup
from rare_fights import Refused, rare_fights
from rust_engine import ENGINE, text
from seeds import seeds_for
from write_saved_battles import id_for, save_of
from xpired import codec
from xpired.battle import Battle, IllegalOrderError
from xpired.bots import CAREFUL, Bot, view_for
from xpired.dice import Dice
from xpired.events import (
    BattleStarted,
    EndTurn,
    Event,
    Order,
    OrderGiven,
    TeamBriefed,
    ThrowGrenade,
    TurnStarted,
    UnitDamaged,
    UnitKilled,
    UnitMoved,
)
from xpired.games import PLAYER, Blast, Games, PlayerUpdate

_NAMES = {"win32": "xpired_adapter.dll", "darwin": "libxpired_adapter.dylib"}
LIBRARY = ENGINE / "target" / "release" / _NAMES.get(sys.platform, "libxpired_adapter.so")

PLAYERS = {"soldiers": "person", "aliens": "hunter_bot"}
# After this many orders, the person only ends the turn, until the battle is over.
MOST_ORDERS = 40
ORDERS_AFTER_GOING_BACK = 4
MOST_FAILURES = 5

# What has to come up. A comparison proves nothing about what never did.
CASES = (
    "The bots moved in view",
    "The bots had a turn in which nobody saw them move",
    "The bots hurt somebody",
    "The bots killed somebody",
    "An order of the person ended the battle",
    "The battle ended in the turn of the bots",
    "The soldiers won",
    "The aliens won",
    "Nobody won",
    "A shot was offered",
    "A throw was offered",
    "A door was offered",
    "Reloading was offered",
    "Overwatch was offered",
    "Somebody had no actions left",
    "An order was refused",
    "An order to an alien was refused",
    "An order was refused after the battle",
    "A preview named a soldier",
    "A preview named an alien",
    "A preview named a building",
    "A preview was refused",
    "A preview was refused after the battle",
    "Only a part of what was known was asked for",
    "A battle was loaded in the middle of a turn",
    "A battle was loaded after its end",
    "A battle went back to its beginning",
    "A battle went back to an order of the person",
    "A battle went back into the turn of the bots",
    "A battle went on after going back",
    "A battle came back to its end after going back",
    "A battle was started again",
)

COVERED = Counter[str]()


def count(case: str, times: int = 1) -> None:
    if case not in CASES:
        raise ValueError(f"This is not in the list of cases: {case}")
    COVERED[case] += times


class Adapter:
    """The `SimMediator`, called as `engine/adapter/include/xpired_adapter.h` describes it."""

    def __init__(self, folder: Path) -> None:
        self._library = library = CDLL(LIBRARY)
        library.xpired_new.argtypes = [c_char_p, c_char_p, POINTER(c_void_p)]
        library.xpired_ask.argtypes = [c_void_p, c_char_p]
        library.xpired_free_text.argtypes = library.xpired_free.argtypes = [c_void_p]
        # With `c_char_p`, `ctypes` would copy the text and forget the pointer, and then nobody
        # could give the text back.
        library.xpired_new.restype = library.xpired_ask.restype = c_void_p
        library.xpired_free_text.restype = library.xpired_free.restype = None
        self._adapter = c_void_p()
        made = self._read(library.xpired_new(bytes(folder), b"compare", byref(self._adapter)))
        if made != '{"answer":null}':
            raise RuntimeError(made)

    def ask(self, request: object) -> str:
        return self._read(self._library.xpired_ask(self._adapter, text(request).encode()))

    def _read(self, answer: int) -> str:
        copy = string_at(answer).decode()
        self._library.xpired_free_text(answer)
        return copy

    def free(self) -> None:
        self._library.xpired_free(self._adapter)


class OpenGames(Games):
    def battle_of(self, number: int) -> Battle:
        """Return the whole battle, which a player never gets. Making up orders takes it."""
        return self._find(number).battle


def _as_she_writes(event: Event) -> object:
    """Leave out what only recordings have: their format, and why an order was given."""
    if not isinstance(event, TeamBriefed | OrderGiven):
        return event
    kept = [field.name for field in fields(event) if field.name not in {"format", "why"}]
    return {"type": event.tag} | {name: getattr(event, name) for name in kept}


class Both:
    """One battle that the `SimMediator` and `games.py` have open at the same time.

    Every method does the same thing with both, and raises a `DifferenceError` when their answers
    are not the same text.
    """

    def __init__(self, folder: Path, setup: BattleStarted, dice: Dice) -> None:
        self._dice = dice
        self._recordings = folder / "python"
        self._recordings.mkdir()
        # The number of a battle in `games.py`, and its ID.
        self._number, self._id = 1, id_for("Compared")
        self._ids = {self._number: self._id}
        start = Battle(setup)
        codec.save(self._recording(), start.events)
        save = folder / "rust" / self._id / "save.jsonl"
        save.parent.mkdir(parents=True)
        save.write_bytes(save_of(start, self._id))
        self.adapter = Adapter(folder / "rust")
        self._games = OpenGames(self._recordings)

    @property
    def battle(self) -> Battle:
        return self._games.battle_of(self._number)

    def _recording(self) -> Path:
        return self._recordings / f"{self._number}.jsonl"

    def _compare(self, request: object, found: str, expected: object) -> None:
        python = text(expected)
        if found != python:
            raise DifferenceError(Difference({"ask": request}, python, found))

    def _ask(self, name: str, expected: object, **request: object) -> None:
        """Send a request about the open battle, and compare the answer."""
        whole = {name: {"battle_id": self._id, **request}}
        self._compare(whole, self.adapter.ask(whole), expected)

    def _answer(self, update: PlayerUpdate, known: int = 0) -> object:
        return {
            "answer": {
                "battle_id": self._id,
                "events": [_as_she_writes(event) for event in update.events[known:]],
                "known": len(self.battle.known[PLAYER]),
                "choices": update.choices,
                "is_over": update.over,
                "notices": [],
            }
        }

    def look(self, known: int = 0) -> PlayerUpdate:
        """Compare everything that the soldiers know, without the first `known` events."""
        update = self._games.load(self._number)
        self._ask("update", self._answer(update, known), team=PLAYER, known=known)
        return update

    def give(self, order: Order) -> None:
        """Give an order that may not be allowed. Before a throw, ask what it would do."""
        if isinstance(order, ThrowGrenade):
            self.preview(order)
        first, was_over = len(self.battle.events), self.battle.ended is not None
        try:
            update = self._games.give(self._number, order)
        except IllegalOrderError as error:
            self._ask("order", _refused(error), team=PLAYER, order=order)
            count("An order was refused after the battle" if was_over else "An order was refused")
            unit = self.battle.units.get(getattr(order, "unit", 0))
            count("An order to an alien was refused", unit is not None and unit.side != PLAYER)
            known = self._dice.roll(0, len(self.battle.known[PLAYER]))
            count("Only a part of what was known was asked for", known > 0)
            self.look(known)
            return
        self._ask("order", self._answer(update), team=PLAYER, order=order)
        _count_update(update, self.battle.events[first:])

    def preview(self, throw: ThrowGrenade) -> None:
        try:
            blast = self._games.preview(self._number, throw)
        except IllegalOrderError as error:
            expected = _refused(error)
            after = " after the battle" if self.battle.ended else ""
            count(f"A preview was refused{after}")
        else:
            expected = {"answer": blast}
            _count_blast(self.battle, blast)
        self._ask("preview", expected, team=PLAYER, unit=throw.unit, at=throw.at)

    def load(self, orders: int | None = None) -> None:
        """Load both from their files. The bots of hers may have to finish their turn then."""
        self._games = OpenGames(self._recordings)
        opened = _opened(self._id, is_over=self.battle.ended is not None)
        self._ask("load", opened, players=PLAYERS, orders=orders)
        self.look()

    def go_back(self) -> str:
        """Go back to a random order, and return the recording as it was before."""
        whole = self._recording().read_text(encoding="utf-8")
        events = self.battle.events
        given = [
            (index, event.side)
            for index, event in enumerate(events)
            if isinstance(event, OrderGiven)
        ]
        orders = self._dice.roll(0, len(given))
        # When the next order is one of a bot, she lets the bots finish their turn. `games.py` does
        # not, so its save is cut only where the person decides next.
        end = orders
        while end < len(given) and given[end][1] != PLAYER:
            end += 1
        if end < len(given):
            codec.save(self._recording(), events[: given[end][0]])
        count("A battle went back to its beginning", orders == 0)
        count("A battle went back into the turn of the bots", end > orders)
        count("A battle went back to an order of the person", 0 < orders == end < len(given))
        self.load(orders)
        return whole

    def come_back(self, whole: str) -> None:
        """Load the end again. Going back changes no save before the next order."""
        self._recording().write_text(whole, encoding="utf-8", newline="\n")
        self.load()
        count("A battle came back to its end after going back")

    def start_again(self) -> None:
        update = self._games.start_again(self._number)
        request = {"start_again": {"battle_id": self._id, "players": PLAYERS}}
        found = self.adapter.ask(request)
        # Nobody can know the new ID before. If there is none, the comparison shows the answer.
        new = json.loads(found).get("answer", {}).get("battle_id", "A new ID")
        self._compare(request, found, _opened(new, is_over=update.over))
        self._number, self._id = update.game, new
        self._ids[self._number] = new
        self.look()
        count("A battle was started again")

    def compare_lists(self) -> None:
        """Compare what the two lists of saves say about each battle, apart from the time."""
        found = json.loads(self.adapter.ask({"saves": {}}))["answer"]
        labels = {save["battle_id"]: save["label"] for save in found}
        hers = [
            [each, *(labels[each][name] for name in ("turn", "is_over", "winner"))]
            for each in sorted(labels)
        ]
        listed = {self._ids[game.game]: game for game in self._games.list()}
        ours = [
            [each, listed[each].turn, listed[each].over, listed[each].winner]
            for each in sorted(listed)
        ]
        self._compare({"saves": {}}, text(hers), ours)


def _opened(battle_id: str, *, is_over: bool) -> object:
    return {"answer": {"battle_id": battle_id, "is_over": is_over, "notices": ()}}


def _refused(error: IllegalOrderError) -> object:
    return {"problem": {"kind": "refused", "message": str(error), "detail": None}}


def _count_update(update: PlayerUpdate, events: Sequence[Event]) -> None:
    """Count what came of an order. `events` has everything that happened, and not only in view."""
    bots_played = any(isinstance(event, OrderGiven) and event.side != PLAYER for event in events)
    if bots_played:
        start = next(
            index
            for index, event in enumerate(update.events)
            if isinstance(event, TurnStarted) and event.side != PLAYER
        )
        told = {type(event) for event in update.events[start:]}
        count("The bots moved in view", UnitMoved in told)
        count("The bots had a turn in which nobody saw them move", UnitMoved not in told)
        count("The bots hurt somebody", UnitDamaged in told)
        count("The bots killed somebody", UnitKilled in told)
    if update.over:
        count(
            "The battle ended in the turn of the bots"
            if bots_played
            else "An order of the person ended the battle"
        )
    for each in update.choices:
        count("A shot was offered", bool(each.shots))
        count("A throw was offered", bool(each.throws))
        count("A door was offered", bool(each.doors))
        count("Reloading was offered", each.reload)
        count("Overwatch was offered", each.overwatch)
        count("Somebody had no actions left", not each.actions)


def _count_blast(battle: Battle, blast: Blast) -> None:
    sides = {battle.units[each].side for each in blast.units}
    count("A preview named a soldier", "soldiers" in sides)
    count("A preview named an alien", "aliens" in sides)
    count("A preview named a building", bool(blast.buildings))


def _order_of_a_bot(battle: Battle) -> Order:
    return Bot(battle.setup, PLAYER, CAREFUL).next_order(view_for(battle, PLAYER))[0]


def _next_order(both: Both, dice: Dice, update: PlayerUpdate) -> Order:
    """Take a bot's order, any that is allowed, or one that may not be."""
    battle, kind = both.battle, dice.roll(1, 4)
    if kind == 1:
        return strange_order(dice, battle)
    if kind == 2:
        return _order_of_a_bot(battle)
    return random_order(dice, battle, update.choices)


def play(both: Both, dice: Dice, script: Iterable[Order | Refused]) -> None:
    """Play a battle to its end, with everything else that both can do in between."""
    both.load(0)
    for order in script:
        # A script moves both teams. Here the aliens have a bot, so their orders are refused.
        both.give(order.order if isinstance(order, Refused) else order)
    _give_orders(both, dice, MOST_ORDERS)
    while not both.battle.ended:
        both.give(EndTurn())
    winner = both.battle.ended.winner
    count(f"The {winner} won" if winner else "Nobody won")
    both.give(EndTurn())
    thrower = pick(dice, list(both.battle.units.values()))
    both.give(ThrowGrenade(thrower.id, thrower.position))
    both.load()
    count("A battle was loaded after its end")
    both.come_back(both.go_back())
    both.go_back()
    if not both.battle.ended:
        count("A battle went on after going back")
        # Until an order is allowed, her save still has the later ones, and the file that was cut
        # does not. A bot gives only orders that are allowed.
        both.give(_order_of_a_bot(both.battle))
        _give_orders(both, dice, ORDERS_AFTER_GOING_BACK)
        both.load()
    both.start_again()
    _give_orders(both, dice, ORDERS_AFTER_GOING_BACK)
    both.compare_lists()


def _give_orders(both: Both, dice: Dice, most: int) -> None:
    update = both.look()
    for _ in range(most):
        if both.battle.ended:
            return
        both.give(_next_order(both, dice, update))
        if not both.battle.ended and chance(dice, 8):
            both.load()
            count("A battle was loaded in the middle of a turn")
        update = both.look()


class Fight(NamedTuple):
    name: str
    # What the dice for the orders start from, so that a battle is the same in every run.
    seed: int
    setup: BattleStarted
    script: Sequence[Order | Refused] = ()


def fights(kind: str, numbers: Iterable[int]) -> Iterator[Fight]:
    if kind == "by hand":
        for number, (name, setup, script) in enumerate(rare_fights()):
            yield Fight(f"Rare {name}", number, setup, script)
    for number in numbers:
        if kind == "rough":
            yield Fight(f"Rough {number}", number, rough_setup(Dice(number, "map")))
        else:
            for land, setup in generated_setups(number):
                yield Fight(f"Seed {number} {land}", number, setup)


def compare(kind: str, numbers: Iterable[int]) -> tuple[int, Counter[str]]:
    """Return how often the two disagreed, and what came up."""
    COVERED.clear()
    failed = 0
    for name, seed, setup, script in fights(kind, numbers):
        dice = Dice(seed, "map")
        with TemporaryDirectory(prefix="xpired-compare-") as folder:
            both = Both(Path(folder), setup, dice)
            try:
                play(both, dice, script)
            except DifferenceError as error:
                question, python, rust = error.difference
                where = first_difference(json.loads(python), json.loads(rust))
                orders = sum(isinstance(event, OrderGiven) for event in both.battle.events)
                print(
                    f"{name}: they disagree after {orders} orders.\n"
                    f"  Request: {text(question['ask']):.600}\n  First difference: {where}",
                    flush=True,
                )
                failed += 1
            finally:
                both.adapter.free()
    return failed, COVERED


# How many seeds of each kind are in the short list. The long one has all of these too.
SHORT = {"rough": 201, "seeds": 5}
LONG = {kind: 10 * (many - 1) + 1 for kind, many in SHORT.items()}
AT_A_TIME = {"rough": 10, "seeds": 1}


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    lists = parser.add_mutually_exclusive_group()
    lists.add_argument("--short", action="store_true", help="play the list that check.py plays")
    lists.add_argument("--long", action="store_true", help="play ten times as many")
    parser.add_argument("--first", type=int, help="the first seed, or the whole range if left out")
    parser.add_argument("--rough", type=int, default=0, help="how many small random battles")
    parser.add_argument("--seeds", type=int, default=0, help="how many seeds, three battles each")
    options = parser.parse_args()
    build = ["cargo", "build", "--quiet", "--release", "--locked", "--package", "xpired-adapter"]
    subprocess.run(build, cwd=ENGINE, check=True)  # noqa: S603  Nothing here comes from outside
    is_list = options.short or options.long
    many: dict[str, Any] = {"rough": options.rough, "seeds": options.seeds}
    if is_list:
        many = LONG if options.long else SHORT
    parts: list[tuple[str, tuple[int, ...]]] = [("by hand", ())] if is_list else []
    for kind, size in AT_A_TIME.items():
        seeds = seeds_for(many[kind], options.first)
        parts += [(kind, some) for some in batched(seeds, size, strict=False)]
    failed, covered = 0, Counter[str]()
    with ProcessPoolExecutor() as pool:
        for done in as_completed([pool.submit(compare, *part) for part in parts]):
            disagreements, came_up = done.result()
            failed += disagreements
            covered += came_up
            if failed >= MOST_FAILURES:
                pool.shutdown(cancel_futures=True)
                break
    for case in CASES:
        print(f"{case}: {covered[case]}")
    missing = [case for case in CASES if is_list and not covered[case]]
    if missing:
        print("This compared too little, because these never came up:")
        print("\n".join(f"  {case}" for case in missing))
    print(f"They disagree {failed} times." if failed else "They agree.")
    sys.exit(failed > 0 or bool(missing))


if __name__ == "__main__":
    main()
