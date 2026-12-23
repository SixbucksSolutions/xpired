from pathlib import Path

from xpired import codec
from xpired.battle import replay
from xpired.events import FORMAT, BattleStarted, EndTurn, OrderGiven, Reloaded

SAVED = Path(__file__).parent.parent / "viewer" / "tests" / "battle.jsonl"


def test_saved_recording_still_replays_the_same() -> None:
    """Fail when the rules change but `FORMAT` does not, which would break old saves."""
    events = codec.from_lines(SAVED.read_text(encoding="utf-8"))
    start = events[0]
    assert isinstance(start, BattleStarted)
    assert start.format == FORMAT
    assert replay(events).events == events


def test_text_is_written_as_it_is_and_read_again() -> None:
    # Some of these end a line for Python, but not in a recording.
    why = "\u00e4\u2028\u2029\u0085 \U0001f600"
    events = [OrderGiven("soldiers", EndTurn(), why), Reloaded(1)]
    text = codec.to_lines(events)
    assert why in text
    assert codec.from_lines(text) == events
