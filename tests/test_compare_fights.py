"""The comparison of whole battles has to find mistakes, so it gets an engine that makes some."""

import json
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
from rust_engine import text
from xpired import codec

SHOT = "unit.ammo -= 1"


def test_long_answers_are_written_like_recordings() -> None:
    for _, setup in generated_setups(3):
        assert json.loads(text(setup)) == codec.encode(setup)
        assert codec.decode(type(setup), json.loads(text(setup))) == setup


def test_an_engine_without_mistakes_agrees() -> None:
    program = python_program("battle.py", SHOT, SHOT)
    fights = chain(rough_fights(range(8)), islice(scripted_fights(), 8))
    seeds = chain(islice(generated_fights([2]), 1), whole_fights([5]))
    assert compare(program, chain(fights, seeds)) == 0
    program.stop()


@pytest.mark.parametrize(
    ("module", "right", "wrong"),
    [
        ("battle.py", SHOT, "unit.ammo -= 2"),
        ("battle.py", "if by.side != self.active", ""),
        ("battle.py", "replace(event, by=UNKNOWN_UNIT)", "event"),
        ("grid.py", "< building.needs", "<= building.needs"),
        ("paths.py", "rules.diagonal_cost", "3"),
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
    program = python_program(module, right, wrong)
    fights = chain(scripted_fights(), rough_fights(range(60)))
    assert compare(program, fights, most=1) == 1
    (file,) = tmp_path.iterdir()
    saved = json.loads(file.read_text(encoding="utf-8"))
    *before, last = saved["questions"]
    right_engine = BattleAnswers()
    for question in before:
        answer_line(right_engine, question)
        program.ask(question)
    assert json.loads(answer_line(right_engine, last)) == saved["expected"]
    assert json.loads(program.ask(last)) == saved["rust"] != saved["expected"]
    # A battle that shows one mistake does not need much of the map.
    assert len(before[0]["setup"]["map"]["tiles"] if before else ()) < 40
    program.stop()
