from dataclasses import replace
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from helpers import field
from xpired import typescript
from xpired.battle import first_difference, replay
from xpired.battle_map import BattleMap
from xpired.bots import CAREFUL, Bot, play, view_for
from xpired.codec import BadRecordingError, decode, encode, from_lines, to_lines
from xpired.dice import MAX_SEED, Dice
from xpired.drawing import GRASS
from xpired.events import (
    BattleEnded,
    BattleStarted,
    Order,
    ShotFired,
    UnitDamaged,
    UnitKilled,
    UnitMoved,
)
from xpired.map_data import MapData
from xpired.scenario import new_battle
from xpired.terrain import ALIENS

seeds = st.integers(0, MAX_SEED)


def test_dice_match_the_published_generator() -> None:
    dice = Dice(1234567)
    # A roll keeps the top 32 of the 64 bits the generator returns.
    published = [6457827717110365317, 3203168211198807973, 9817491932198370423]
    assert [dice.roll(0, 2**32 - 1) for _ in published] == [n >> 32 for n in published]


@given(seeds, st.integers(-50, 50), st.integers(0, 100))
def test_dice_stay_in_range(seed: int, low: int, spread: int) -> None:
    dice = Dice(seed)
    assert all(low <= dice.roll(low, low + spread) <= low + spread for _ in range(20))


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


def test_bot_does_not_use_what_its_side_cannot_see() -> None:
    setup = new_battle(1)
    taken = {unit.position for unit in setup.units}
    neighbors = BattleMap(setup.map).paths.neighbors
    hidden = tuple(
        replace(unit, position=next(tile for tile, _ in neighbors(unit.position)))
        if unit.side == "aliens"
        else unit
        for unit in setup.units
    )
    assert len({unit.position for unit in hidden} | taken) == len(taken) + ALIENS
    orders: list[tuple[Order, str]] = []
    for units in (setup.units, hidden):
        fight = replay([replace(setup, units=units)])
        assert not fight.spotted["soldiers"]
        bot = Bot(fight.setup, "soldiers", CAREFUL)
        orders.append(bot.next_order(view_for(fight, "soldiers")))
    assert orders[0] == orders[1]


def test_viewer_types_are_up_to_date() -> None:
    path = Path(__file__).parents[1] / "viewer" / "src" / "events.ts"
    assert path.read_text(encoding="utf-8") == typescript.generate()
