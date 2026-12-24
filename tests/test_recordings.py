"""Recordings: how Python writes and reads them, and that saved ones still replay the same."""

import json
from dataclasses import replace
from pathlib import Path

import pytest

from helpers import battle, field, ground, unit
from write_saved_battles import FOR_THE_VIEWER, RECORDINGS
from xpired import typescript
from xpired.battle import replay
from xpired.codec import BadRecordingError, decode, encode, from_lines, to_lines
from xpired.drawing import GRASS
from xpired.events import FORMAT, SIDES, BattleStarted, EndTurn, OrderGiven, Reloaded, Side
from xpired.map_data import MapData


@pytest.mark.parametrize(
    "file", [*sorted(RECORDINGS.glob("*.jsonl")), FOR_THE_VIEWER], ids=lambda x: x.stem
)
def test_saved_battles_go_as_they_do_in_rust(file: Path) -> None:
    """Fail when a rule changes and `FORMAT` does not.

    `engine/tests/rules/saved_battles.rs` checks the same files, and says what to do about it.
    """
    saved = file.read_text(encoding="utf-8")
    now = to_lines(replay(from_lines(saved)).events)
    for number, (before, after) in enumerate(zip(saved.split("\n"), now.split("\n"), strict=False)):
        assert before == after, f"Event {number + 1} of {file.name} is different."
    assert saved == now


def test_text_is_written_as_it_is_and_read_again() -> None:
    # Some of these end a line for Python, but not in a recording.
    why = "\u00e4\u2028\u2029\u0085 \U0001f600"
    events = [OrderGiven("soldiers", EndTurn(), why), Reloaded(1)]
    text = to_lines(events)
    assert why in text
    assert from_lines(text) == events


def test_a_recording_in_another_format_is_refused_before_its_fields_are_read() -> None:
    fight = battle(field(), unit(1, "soldiers", ground(1, 1)), unit(2, "aliens", ground(9, 9)))
    start = {**encode(fight.events[0]), "format": FORMAT - 1, "seed": 3}
    text = json.dumps(start) + "\n" + to_lines(fight.events[1:])
    with pytest.raises(BadRecordingError, match=f"reads format {FORMAT}, not {FORMAT - 1}"):
        from_lines(text)


@pytest.mark.parametrize("side", SIDES)
def test_what_a_team_learned_is_no_recording(side: Side) -> None:
    fight = battle(field(), unit(1, "soldiers", ground(1, 1)), unit(2, "aliens", ground(9, 9)))
    start, briefing = fight.events[0], fight.known[side][0]
    assert isinstance(start, BattleStarted)
    own = tuple(unit for unit in start.units if unit.side == side)
    expected = encode(replace(start, units=own)) | {"type": "team_briefed", "side": side}
    del expected["seed"]
    assert encode(briefing) == expected
    with pytest.raises(ValueError, match="starts with a battle_started event"):
        replay(fight.known[side])


@pytest.mark.parametrize(
    "line",
    [
        "not json",
        "[]",
        '{"type":"unknown"}',
        '{"type":"unit_moved","unit":1}',
        '{"type":"unit_moved","unit":1,"to":[1,2,0],"from":[1,1,0]}',
        '{"type":"unit_moved","unit":"one","to":[1,2,0]}',
        # For Python, `True` is a kind of 1.
        '{"type":"unit_moved","unit":true,"to":[1,2,0]}',
        '{"type":"unit_moved","unit":1,"to":[1,2]}',
    ],
)
def test_broken_recordings_are_refused(line: str) -> None:
    with pytest.raises(BadRecordingError, match="Line 1"):
        from_lines(line)


def test_a_tile_is_saved_as_a_short_row() -> None:
    data = field(width=1, height=1)
    saved = encode(data)
    assert saved["tiles"] == [[0, 0, 0, GRASS, 0, 0, 0]]
    assert decode(MapData, saved) == data
    # One number too few, a number for the letter of the ground, and a letter for the height.
    for row in ([0, 0, 0, GRASS, 0, 0], [0, 0, 0, 1, 0, 0, 0], [0, 0, 0, GRASS, GRASS, 0, 0]):
        with pytest.raises(BadRecordingError):
            decode(MapData, saved | {"tiles": [row]})


def test_viewer_types_are_up_to_date() -> None:
    path = Path(__file__).parents[1] / "viewer" / "src" / "events.ts"
    assert path.read_text(encoding="utf-8") == typescript.generate()
