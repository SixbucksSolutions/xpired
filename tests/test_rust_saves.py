"""What only a finished build of the SimMediator can show.

That is how long she takes to load the longest battles there are and to start a new one, how long
the Adapter takes to work out what there is to draw then, and what a crash says about the code.
"""

import ctypes
import json
import re
import subprocess
import sys
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from time import perf_counter
from typing import Any

import pytest

from fight_orders import path_to
from landscapes import with_floors, with_hills
from rust_engine import ENGINE
from test_games import LOAD_LIMIT_SECONDS, with_three_floors
from write_saved_battles import id_for, save_of
from xpired.battle import Battle
from xpired.events import BattleStarted, EndTurn, Move, OrderGiven
from xpired.games import choices_for
from xpired.scenario import new_battle

# A game asks for this after every order, and the player MUST NOT notice.
DRAWING_LIMIT_SECONDS = 0.1
LIBRARY = "xpired_adapter.dll" if sys.platform == "win32" else "libxpired_adapter.so"
PROGRAM = ENGINE / "target" / "release" / ("battles.exe" if sys.platform == "win32" else "battles")


class Battles:
    def __init__(self, folder: Path) -> None:
        self._program = PROGRAM
        self.folder = folder

    def run(self, *words: str) -> str:
        command = [self._program, "--folder", self.folder, *words]
        done = subprocess.run(  # noqa: S603  Only a program of this repository gets here
            command, capture_output=True, encoding="utf-8", check=False
        )
        assert done.returncode == 0, done.stderr
        return done.stdout


class Adapter:
    """Asks the finished library, as a game in C++ does."""

    def __init__(self, folder: Path) -> None:
        self._library = ctypes.CDLL(str(PROGRAM.with_name(LIBRARY)))
        # Without this, Python cuts a pointer down to 32 bits.
        self._library.xpired_new.restype = ctypes.c_void_p
        self._library.xpired_ask.restype = ctypes.c_void_p
        self._adapter = ctypes.c_void_p()
        path = str(folder).encode()
        self._take(self._library.xpired_new(path, b"Test", ctypes.byref(self._adapter)))

    def close(self) -> None:
        self._library.xpired_free(self._adapter)

    def _take(self, answer: int) -> dict[str, Any]:
        text = ctypes.string_at(answer)
        self._library.xpired_free_text(ctypes.c_void_p(answer))
        reply: dict[str, Any] = json.loads(text)
        return reply

    def ask(self, name: str, **about: object) -> tuple[dict[str, Any], float]:
        """Return the answer, and the shortest time of three tries in seconds."""
        request = json.dumps({name: about}).encode()
        times: list[float] = []
        reply: dict[str, Any] = {}
        for _ in range(3):
            before = perf_counter()
            answer = self._library.xpired_ask(self._adapter, request)
            times.append(perf_counter() - before)
            reply = self._take(answer)
        return reply["answer"], min(times)


@pytest.fixture(scope="session")
def built() -> None:
    packages = ["--package", "xpired-mediator", "--package", "xpired-adapter"]
    build = ["cargo", "build", "--quiet", "--release", "--locked", *packages]
    subprocess.run(build, cwd=ENGINE, check=True)  # noqa: S603  Nothing here comes from outside


@pytest.fixture
def battles(built: None, tmp_path: Path) -> Battles:  # noqa: ARG001  It only has to be there
    return Battles(tmp_path)


def with_more_floors(setup: BattleStarted) -> BattleStarted:
    return replace(setup, map=with_floors(setup.map))


def everybody_walks(setup: BattleStarted) -> Battle:
    """Let everybody walk as far as they can with every action, which takes the longest to replay.

    Both teams look around after every step, and nobody may die before the time is up.
    """
    battle = Battle(setup)
    while not battle.ended:
        for unit in battle.living(battle.active):
            while unit.actions:
                choices = choices_for(battle, unit)
                farthest = max(choices.steps, key=lambda step: (step.cost, step.to))
                battle.submit(Move(unit.id, path_to(choices, farthest.to)))
        battle.submit(EndTurn())
    return battle


@pytest.mark.timing
@pytest.mark.parametrize(
    "start",
    [lambda: with_more_floors(new_battle(32)), with_three_floors],
    ids=["more floors", "three floors"],
)
def test_rust_loads_and_starts_the_longest_battles_in_time(
    battles: Battles, start: Callable[[], BattleStarted]
) -> None:
    setup = start()
    setup = replace(setup, map=with_hills(setup.map))
    tough = replace(setup, units=tuple(replace(each, hp=500) for each in setup.units))
    battle = everybody_walks(tough)
    orders = [event.order for event in battle.events if isinstance(event, OrderGiven)]
    walks = [order for order in orders if isinstance(order, Move)]
    ends = 2 * setup.max_turns
    # This is about the longest battle only if everybody used every action, and went far with it.
    assert len(orders) == len(setup.units) * setup.max_turns * setup.rules.actions_per_turn + ends
    assert sum(len(walk.path) for walk in walks) > 5 * len(walks)
    battle_id = id_for("The longest battle")
    save = battles.folder / battle_id / "save.jsonl"
    save.parent.mkdir(parents=True)
    save.write_bytes(save_of(battle, battle_id))

    # The program prints how long it takes to load the battle, and to start it again. The best of
    # three tries counts.
    tries = [re.findall(r"(\d+) ms", battles.run("time", battle_id)) for _ in range(3)]
    load, again = (min(map(int, times)) / 1000 for times in zip(*tries, strict=True))
    assert load < LOAD_LIMIT_SECONDS
    assert again < LOAD_LIMIT_SECONDS
    # A new battle also needs a map. This even plays it to its end.
    before = perf_counter()
    battles.run("play", setup.seed)
    assert perf_counter() - before < LOAD_LIMIT_SECONDS
    _check_that_drawing_is_quick(battles.folder, battle_id, len(orders))


def _check_that_drawing_is_quick(folder: Path, battle_id: str, orders: int) -> None:
    """Ask for everything that a game needs to draw the end of a battle.

    The last order is left out, so that the aliens can still do something. All that they did in
    their turn is new to the soldiers, as it is for a player after the turn of the bots.
    """
    adapter = Adapter(folder)
    players = {"soldiers": "person", "aliens": "person"}
    adapter.ask("load", battle_id=battle_id, players=players, orders=orders - 1)
    for team, unit in (("soldiers", 1), ("aliens", 5)):
        about = {"battle_id": battle_id, "team": team}
        update, _ = adapter.ask("update", **about, known=0)
        kinds = [event["type"] for event in update["events"]]
        turn = len(kinds) - 1 - kinds[::-1].index("turn_started")
        # A battle in which hardly anything happened would show nothing.
        assert len(kinds) > 2000
        assert len(kinds) - turn > 50
        asked = [
            adapter.ask("scene", **about, known=len(kinds)),
            adapter.ask("changes", **about, known=turn),
            adapter.ask("click", **about, unit=unit, on={"tile": [0, 0, 0]}, throwing=False),
        ]
        assert max(seconds for _, seconds in asked) < DRAWING_LIMIT_SECONDS
        assert len(asked[1][0]["changes"]) == len(kinds) - turn
    adapter.close()


def test_a_crash_in_a_finished_build_says_where_it_was(built: None) -> None:  # noqa: ARG001
    # `cargo test` builds without the settings of a finished build, so it cannot notice when those
    # leave the lines out. This runs one of its tests again with them.
    name = "mediator::tests::a_panic_ends_the_battle_until_somebody_loads_it"
    test = ["cargo", "test", "--release", "--locked", "--package", "xpired-mediator", "--lib"]
    done = subprocess.run(  # noqa: S603  Nothing here comes from outside
        [*test, "--", "--exact", name],
        cwd=ENGINE,
        capture_output=True,
        encoding="utf-8",
        check=False,
    )
    assert "1 passed" in done.stdout, done.stdout + done.stderr
    # What the log gets comes from the program. It MUST NOT say who built it.
    program = PROGRAM.read_bytes()
    for private in (ENGINE.parent, Path.home()):
        assert str(private).encode() not in program
