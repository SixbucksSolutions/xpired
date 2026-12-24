"""The comparison of speed has to work and to notice different battles. How fast is not tested."""

import json
import sys
from dataclasses import replace
from pathlib import Path

import pytest

import compare_speed
from battle_answers import python_program
from compare_speed import ENGINES, Engines, Pair, more_maps, more_units, until_last_order
from helpers import battle, field, ground, unit
from rust_engine import DisagreementError, Program
from xpired import codec
from xpired.battle import Battle, replay
from xpired.events import OrderGiven

TINY = battle(
    field(), unit(1, "soldiers", ground(2, 5), hp=50), unit(2, "aliens", ground(9, 5), hp=50)
).setup
SHOT = "unit.ammo -= 1"


def with_mistake(wrong: str) -> Engines:
    """Put a sim engine in Python with a mistake in the place of the one in Rust."""

    def start() -> Program:
        return python_program("battle.py", SHOT, wrong, compare_speed.PYTHON_PROGRAM)

    return {**ENGINES, "Rust": start}


def test_both_sim_engines_are_measured_on_the_same_battle() -> None:
    with Pair(ENGINES) as pair:
        recording = pair.measure(TINY)
        pair.measure(TINY)
    orders = sum(isinstance(event, OrderGiven) for event in codec.from_lines(recording))
    assert pair.times.keys() >= {"start", "play", "write", "read", "replay", "orders", "load"}
    for name, times in pair.times.items():
        assert times.keys() == {"Python", "Rust"}
        for values in times.values():
            assert len(values) == 2 * (orders if name == "orders" else 1)
            assert min(values) > 0


def test_a_different_battle_is_noticed() -> None:
    # Without the text, an order that only one of them allows would be enough. That comes later,
    # when both play the orders of the first one again.
    differs = pytest.raises(DisagreementError, match="The battles differ after 'play'")
    with Pair(with_mistake("unit.ammo -= 2")) as pair, differs:
        pair.measure(TINY)


def test_a_sim_engine_that_fails_is_noticed() -> None:
    engines = with_mistake('raise ValueError("Broken")')
    with Pair(engines) as pair, pytest.raises(DisagreementError, match="Broken"):
        pair.measure(TINY)


def test_a_saved_battle_ends_before_its_last_order() -> None:
    with Pair({"Python": ENGINES["Python"]}) as pair:
        events = codec.from_lines(pair.measure(TINY))
    saved = codec.from_lines(until_last_order(codec.to_lines(events)))
    assert events[: len(saved)] == saved
    assert isinstance(events[len(saved)], OrderGiven)
    assert not any(isinstance(event, OrderGiven) for event in events[len(saved) + 1 :])
    assert replay(saved).ended is None


def test_larger_battles_keep_everything_else() -> None:
    small = more_maps(1)
    large = more_maps(2)
    assert len(large.map.tiles) > len(small.map.tiles)
    assert replace(large, map=small.map) == small
    crowded = more_units(small, 3)
    assert len(crowded.units) == 3 * len(small.units)
    assert replace(crowded, units=small.units) == small
    # A battle refuses two units on the same tile, or with the same ID.
    for setup in (small, large, crowded):
        Battle(setup)


def test_two_saved_runs_are_compared(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    def save(name: str, milliseconds: float, orders: int) -> Path:
        cases = {
            "Same": {"play": {"Rust": [milliseconds, milliseconds]}, "orders": {"Rust": [1.0]}},
            "Changed": {"orders": {"Rust": [1.0] * orders}},
        }
        saved = {"about": {"Commit": name}, "results": {"Battles": cases}}
        file = tmp_path / name
        file.write_text(json.dumps(saved), encoding="utf-8")
        return file

    compare_speed.print_comparison(save("old", 20, 3), save("new", 15, 4))
    before, _, after = capsys.readouterr().out.partition("Battles: Changed")
    assert "Commit: old" in before
    assert "Now: new" in before
    assert "-25.0%" in before
    assert "Not compared" not in before
    assert "Not compared" in after


def test_every_kind_of_work_is_printed(capsys: pytest.CaptureFixture[str]) -> None:
    times = compare_speed.measure_seeds(ENGINES, [2])
    compare_speed.print_details("Details", compare_speed.WORK | compare_speed.WAITS, times)
    details = capsys.readouterr().out
    for name in (*compare_speed.WORK.values(), *compare_speed.WAITS.values(), *ENGINES):
        assert name in details
    compare_speed.print_cases("Cases", {"One case": times})
    cases = capsys.readouterr().out
    columns = dict(compare_speed.COLUMNS)
    if sys.platform != "linux":
        columns.pop(compare_speed.MEMORY)
    for name in ("One case", *columns.values(), *ENGINES):
        assert name in cases
