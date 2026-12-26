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

# The code in battle.py that takes a round out of a weapon. `python_program` in battle_answers.py
# starts a sim engine in which this is wrong, and says why.
SHOT = "unit.ammo -= 1"


# Reads only the start of a question. It stops when that asks for it, and answers "Here" otherwise.
STOPS = """
import os
if b"stop" not in os.read(0, 20):
    print("Here", flush=True)
    os.read(0, 1)
"""


def test_a_program_that_stops_is_started_again() -> None:
    # No pipe has room for a question this long, so writing it fails when the program is gone.
    questions = [{"ask": "stop" + "x" * 1_000_000}, {"ask": "go on"}]
    with Program([sys.executable, "-c", STOPS]) as program:
        assert [program.ask(question) for question in questions] == [STOPPED, "Here"]


def played_by_bots() -> Fight:
    """Return a battle about which nothing is asked before bots have played it to its end."""
    fighters = unit(1, "soldiers", ground(2, 5), hp=99), unit(2, "aliens", ground(9, 5), hp=99)
    return "Played by bots", battle(field(), *fighters).setup, lambda duel: duel.play()


@pytest.mark.parametrize(
    ("asked", "mistake"),
    [
        # The question that has to show a mistake, and the file, the right code and the wrong one.
        # Each mistake shows only in the answers to one question, apart from the last one.
        #
        # - A side is told who fired or threw a grenade, although it did not see that.
        # - Somebody without actions is offered to reload.
        # - The preview of a grenade names only whoever is right where it lands.
        # - Every tile that a side saw before counts as seen at the start.
        # - Bots think that weapons do more damage.
        # - A shot takes two rounds.
        ("submit", ("battle.py", "replace(event, unit=UNKNOWN_UNIT)\n", "event\n")),
        ("choices", ("choices.py", "reload=ready and", "reload=")),
        ("blast", ("choices.py", "if each.position in tiles)", "if each.position == throw.at)")),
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
        # A program that only stops has not played by a wrong rule.
        assert saved["rust"] != json.loads(STOPPED)
        *before, last = saved["questions"]
        assert last["ask"] == asked or asked == "play"
        # The saved file has to be enough to see the mistake again. So its questions go to both once
        # more, first those that lead to the difference, and then the one that shows it.
        right_engine = BattleAnswers()
        for question in before:
            answer_line(right_engine, question)
            program.ask(question)
        assert json.loads(answer_line(right_engine, last)) == saved["expected"]
        assert json.loads(program.ask(last)) == saved["rust"] != saved["expected"]
        # A battle that shows one mistake does not need much of the map.
        assert len(before[0]["setup"]["map"]["tiles"]) < 20
