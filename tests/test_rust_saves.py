"""What only a finished build of the SimMediator can show.

That is how long she takes to load the longest battles there are and to start a new one, and what a
crash says about the code.
"""

import re
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from time import perf_counter

import pytest

from longest_battles import STARTS, longest_battle
from rust_engine import ENGINE
from test_games import LOAD_LIMIT_SECONDS
from write_saved_battles import id_for, save_of
from xpired.events import BattleStarted, Move, OrderGiven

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


@pytest.fixture(scope="session")
def built() -> None:
    build = ["cargo", "build", "--quiet", "--release", "--locked", "--package", "xpired-mediator"]
    subprocess.run(build, cwd=ENGINE, check=True)  # noqa: S603  Nothing here comes from outside


@pytest.fixture
def battles(built: None, tmp_path: Path) -> Battles:  # noqa: ARG001  It only has to be there
    return Battles(tmp_path)


@pytest.mark.timing
@pytest.mark.parametrize(
    "start",
    STARTS.values(),
    ids=STARTS.keys(),
)
def test_rust_loads_and_starts_the_longest_battles_in_time(
    battles: Battles, start: Callable[[], BattleStarted]
) -> None:
    battle = longest_battle(start())
    setup = battle.setup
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
