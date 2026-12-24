import json
from dataclasses import replace
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from helpers import battle, field, ground, unit
from xpired import typescript
from xpired.battle import first_difference, replay
from xpired.bots import play
from xpired.codec import BadRecordingError, decode, encode, from_lines, to_lines
from xpired.dice import MAX_SEED
from xpired.drawing import GRASS
from xpired.events import (
    FORMAT,
    SIDES,
    BattleEnded,
    BattleStarted,
    ShotFired,
    Side,
    TeamBriefed,
    UnitDamaged,
    UnitKilled,
    UnitMoved,
)
from xpired.map_data import MapData
from xpired.scenario import new_battle

seeds = st.integers(0, MAX_SEED)


@settings(max_examples=12, deadline=None)
@given(seeds)
def test_every_battle_survives_saving_and_replays_exactly(seed: int) -> None:
    events = play(new_battle(seed)).events
    loaded = from_lines(to_lines(events))
    assert loaded == events
    assert first_difference(loaded, replay(loaded).events) is None


@settings(max_examples=12, deadline=None)
@given(seeds)
def test_every_battle_follows_the_basic_rules(seed: int) -> None:
    setup = new_battle(seed)
    positions = {unit.id: unit.position for unit in setup.units}
    hp = {unit.id: unit.hp for unit in setup.units}
    events = play(setup).events
    for event in events:
        match event:
            case UnitMoved(unit, to):
                assert hp[unit] > 0
                assert to not in [positions[u] for u in positions if hp[u] > 0]
                positions[unit] = to
            case ShotFired():
                assert hp[event.unit] > 0
                assert hp[event.target] > 0
            case UnitDamaged(unit, amount, left):
                assert left == max(0, hp[unit] - amount)
                hp[unit] = left
            case UnitKilled(unit):
                assert hp[unit] == 0
            case _:
                pass
    assert isinstance(events[0], BattleStarted)
    assert isinstance(events[-1], BattleEnded)
    assert sum(isinstance(event, BattleEnded) for event in events) == 1


def test_a_recording_in_another_format_is_refused_before_its_fields_are_read() -> None:
    events = play(new_battle(3)).events
    start = {**encode(events[0]), "format": FORMAT - 1, "seed": 3}
    text = json.dumps(start) + "\n" + to_lines(events[1:])
    with pytest.raises(BadRecordingError, match=f"reads format {FORMAT}, not {FORMAT - 1}"):
        from_lines(text)


def test_changed_recording_is_caught() -> None:
    events = play(new_battle(3)).events
    index = next(i for i, event in enumerate(events) if isinstance(event, ShotFired))
    shot = events[index]
    assert isinstance(shot, ShotFired)
    changed = [
        *events[:index],
        replace(shot, roll=shot.roll % 100 + 1),
        *events[index + 1 :],
    ]
    assert first_difference(changed, replay(changed).events) == index


@pytest.mark.parametrize("side", SIDES)
def test_what_a_side_learned_is_no_recording(side: Side) -> None:
    fight = play(new_battle(3))
    start, briefing = fight.events[0], fight.known[side][0]
    assert isinstance(start, BattleStarted)
    own = tuple(unit for unit in start.units if unit.side == side)
    expected = encode(replace(start, units=own)) | {"type": "team_briefed", "side": side}
    del expected["seed"]
    assert encode(briefing) == expected
    assert not any(isinstance(event, TeamBriefed) for event in fight.events)
    with pytest.raises(ValueError, match="starts with a battle_started event"):
        replay(fight.known[side])


@pytest.mark.parametrize(
    "line",
    [
        "not json",
        "[]",
        '{"type":"unknown"}',
        '{"type":"unit_moved","unit":1}',
        '{"type":"unit_moved","unit":"one","to":[1,2,0]}',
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
    for row in ([0, 0, 0, GRASS, 0, 0], [0, 0, 0, 1, 0, 0, 0], [0, 0, 0, GRASS, GRASS, 0, 0]):
        with pytest.raises(BadRecordingError):
            decode(MapData, saved | {"tiles": [row]})


def test_viewer_types_are_up_to_date() -> None:
    path = Path(__file__).parents[1] / "viewer" / "src" / "events.ts"
    assert path.read_text(encoding="utf-8") == typescript.generate()


@pytest.mark.parametrize("seed", [0, MAX_SEED])
def test_a_battle_with_the_first_or_the_last_seed_replays_exactly(seed: int) -> None:
    events = play(new_battle(seed)).events
    start = events[0]
    assert isinstance(start, BattleStarted)
    assert start.seed == str(seed)
    assert replay(from_lines(to_lines(events))).events == events


@pytest.mark.parametrize("seed", [-1, MAX_SEED + 1])
def test_a_battle_with_a_seed_out_of_range_is_refused(seed: int) -> None:
    units = unit(1, "soldiers", ground(1, 1)), unit(2, "aliens", ground(9, 9))
    with pytest.raises(ValueError, match="A seed is"):
        battle(field(), *units, seed=seed)
