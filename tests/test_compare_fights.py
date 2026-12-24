"""The comparison of whole battles has to find mistakes, so it gets an engine that makes some."""

import json
import sys
from dataclasses import replace
from pathlib import Path

import pytest

import rust_engine
from battle_answers import BattleAnswers, answer_line, python_program
from compare_fights import Fight, compare, rough_fights
from helpers import battle, field, ground, unit
from rust_engine import STOPPED, DisagreementError, Program
from twins import both_engines
from xpired.battle import IllegalOrderError
from xpired.events import EndTurn, Move, Shoot
from xpired.weapons import RIFLE

SHOT = "unit.ammo -= 1"


def test_a_program_that_stops_is_started_again() -> None:
    # No pipe has room for a question this long, so writing it fails when the program is gone.
    questions = [{"ask": "x" * 1_000_000}, {"ask": "short"}]
    with Program([sys.executable, "-c", ""]) as program:
        assert [program.ask(question) for question in questions] == [STOPPED, STOPPED]


def played_by_bots() -> Fight:
    """Return a battle about which nothing is asked before bots have played it to its end."""
    fighters = unit(1, "soldiers", ground(2, 5), hp=99), unit(2, "aliens", ground(9, 5), hp=99)
    return "Played by bots", battle(field(), *fighters).setup, lambda duel: duel.play()


@pytest.mark.parametrize(
    ("asked", "mistake"),
    [
        # Each mistake shows only in the answers to one question, apart from the last one.
        ("submit", ("battle.py", "replace(event, unit=UNKNOWN_UNIT)", "event")),
        ("choices", ("games.py", "reload=ready and", "reload=")),
        ("blast", ("games.py", "if each.position in tiles)", "if each.position == throw.at)")),
        ("state", ("battle.py", "before - now, len(self.events)", "before - now, 0")),
        ("bot_order", ("bots.py", "TYPICAL_DAMAGE = 3", "TYPICAL_DAMAGE = 5")),
        ("play", ("battle.py", SHOT, "unit.ammo -= 2")),
    ],
)
def test_a_wrong_rule_is_found_and_saved(
    asked: str, mistake: tuple[str, str, str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(rust_engine, "DISAGREEMENTS", tmp_path)
    fights = [played_by_bots()] if asked == "play" else rough_fights(range(60))
    with python_program(*mistake) as program:
        assert compare(program, fights, most=1) == 1
        (file,) = tmp_path.iterdir()
        saved = json.loads(file.read_text(encoding="utf-8"))
        # An engine that only stops has not played by a wrong rule.
        assert saved["rust"] != json.loads(STOPPED)
        *before, last = saved["questions"]
        assert last["ask"] == asked or asked == "play"
        right_engine = BattleAnswers()
        for question in before:
            answer_line(right_engine, question)
            program.ask(question)
        assert json.loads(answer_line(right_engine, last)) == saved["expected"]
        assert json.loads(program.ask(last)) == saved["rust"] != saved["expected"]
        # A battle that shows one mistake does not need much of the map.
        assert len(before[0]["setup"]["map"]["tiles"]) < 20


@pytest.mark.parametrize(
    ("right", "wrong"),
    [
        # An order that is not refused any more, news that a side should not get, and other events.
        ("if unit.ammo < 1:", "if unit.ammo < 0:"),
        ("replace(event, unit=UNKNOWN_UNIT)", "event"),
        ("unit.actions = self.setup.rules.actions_per_turn", "unit.actions = 1"),
    ],
)
def test_a_test_of_a_rule_covers_both_engines(
    right: str, wrong: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(rust_engine, "DISAGREEMENTS", tmp_path)

    def play(program: Program) -> None:
        with both_engines(lambda: program):
            one_shot = replace(RIFLE, clip=1)
            fight = battle(
                field(),
                unit(1, "soldiers", ground(2, 5), one_shot, sight=12),
                unit(2, "aliens", ground(11, 5), hp=99, sight=2),
            )
            fight.submit(Move(1, (ground(3, 5),)))
            fight.submit(Shoot(1, 2))
            fight.submit(EndTurn())
            fight.submit(EndTurn())
            with pytest.raises(IllegalOrderError, match="out of ammunition"):
                fight.submit(Shoot(1, 2))

    with python_program("battle.py", SHOT, SHOT) as program:
        play(program)
    with python_program("battle.py", right, wrong) as program, pytest.raises(DisagreementError):
        play(program)
    assert len(list(tmp_path.iterdir())) == 1
