"""The comparison of whole battles has to find mistakes, so it gets a sim engine that makes some."""

import json
import sys
from pathlib import Path

import pytest

import rust_engine
from battle_answers import BattleAnswers, answer_line, python_program
from compare_fights import Fight, compare, rough_fights
from helpers import battle, field, ground, unit
from rust_engine import STOPPED, Program

SHOT = "unit.ammo -= 1"


def test_a_program_that_stops_is_started_again() -> None:
    questions = [{"ask": "x" * 1_000_000}, {"ask": "short"}]
    with Program([sys.executable, "-c", ""]) as program:
        assert [program.ask(question) for question in questions] == [STOPPED, STOPPED]


def played_by_bots() -> Fight:
    fighters = unit(1, "soldiers", ground(2, 5), hp=99), unit(2, "aliens", ground(9, 5), hp=99)
    return "Played by bots", battle(field(), *fighters).setup, lambda duel: duel.play()


@pytest.mark.parametrize(
    ("asked", "mistake"),
    [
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
        assert saved["rust"] != json.loads(STOPPED)
        *before, last = saved["questions"]
        assert last["ask"] == asked or asked == "play"
        right_engine = BattleAnswers()
        for question in before:
            answer_line(right_engine, question)
            program.ask(question)
        assert json.loads(answer_line(right_engine, last)) == saved["expected"]
        assert json.loads(program.ask(last)) == saved["rust"] != saved["expected"]
        assert len(before[0]["setup"]["map"]["tiles"]) < 20
