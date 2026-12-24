"""The comparison of whole battles has to find mistakes, so it gets an engine that makes some."""

import json
import sys
from dataclasses import replace
from itertools import chain, islice
from pathlib import Path

import pytest

import rust_engine
from battle_answers import BattleAnswers, answer_line, python_program
from compare_fights import (
    compare,
    generated_fights,
    rough_fights,
    scripted_fights,
    whole_fights,
)
from fight_setups import generated_setups
from helpers import battle, field, ground, unit
from rust_engine import STOPPED, DisagreementError, Program, text
from twins import both_engines
from xpired import codec
from xpired.battle import IllegalOrderError
from xpired.events import EndTurn, Move, Shoot
from xpired.weapons import RIFLE

SHOT = "unit.ammo -= 1"


def test_long_answers_are_written_like_recordings() -> None:
    for _, setup in generated_setups(3):
        assert json.loads(text(setup)) == codec.encode(setup)
        assert codec.decode(type(setup), json.loads(text(setup))) == setup


def test_a_program_that_stops_is_started_again() -> None:
    # No pipe has room for a question this long, so writing it fails when the program is gone.
    questions = [{"ask": "x" * 1_000_000}, {"ask": "short"}]
    with Program([sys.executable, "-c", ""]) as program:
        assert [program.ask(question) for question in questions] == [STOPPED, STOPPED]


def test_a_mistake_has_to_be_python() -> None:
    with pytest.raises(SyntaxError):
        python_program("paths.py", "rules.diagonal_cost", "3")


def test_an_engine_without_mistakes_agrees() -> None:
    fights = chain(rough_fights(range(8)), islice(scripted_fights(), 8))
    seeds = chain(islice(generated_fights([2]), 1), whole_fights([5]))
    with python_program("battle.py", SHOT, SHOT) as program:
        assert compare(program, chain(fights, seeds)) == 0


@pytest.mark.parametrize(
    ("module", "right", "wrong"),
    [
        ("battle.py", SHOT, "unit.ammo -= 2"),
        ("battle.py", "if by.side != self.active", ""),
        ("battle.py", "replace(event, by=UNKNOWN_UNIT)", "event"),
        ("grid.py", "< building.needs", "<= building.needs"),
        ("paths.py", "grid.rules.diagonal_cost", "3"),
        ("sight.py", "rules.throw_height", "24"),
        ("games.py", "reload=ready and", "reload="),
        ("bots.py", "PATIENCE = 15", "PATIENCE = 16"),
        (
            "bots.py",
            "kills = sum(other.hp <= grenade.damage",
            "kills = sum(other.hp < grenade.damage",
        ),
        ("bots.py", "return self.occupied | self.unsafe", "return self.occupied"),
    ],
)
def test_a_wrong_rule_is_found_and_saved(
    module: str,
    right: str,
    wrong: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(rust_engine, "DISAGREEMENTS", tmp_path)
    fights = chain(scripted_fights(), rough_fights(range(60)))
    with python_program(module, right, wrong) as program:
        assert compare(program, fights, most=1) == 1
        (file,) = tmp_path.iterdir()
        saved = json.loads(file.read_text(encoding="utf-8"))
        # An engine that only stops has not played by a wrong rule.
        assert saved["rust"] != json.loads(STOPPED)
        *before, last = saved["questions"]
        right_engine = BattleAnswers()
        for question in before:
            answer_line(right_engine, question)
            program.ask(question)
        assert json.loads(answer_line(right_engine, last)) == saved["expected"]
        assert json.loads(program.ask(last)) == saved["rust"] != saved["expected"]
        # A battle that shows one mistake does not need much of the map.
        assert len(before[0]["setup"]["map"]["tiles"] if before else ()) < 40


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
