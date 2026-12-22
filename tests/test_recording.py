from pathlib import Path

from xpired import codec
from xpired.battle import replay
from xpired.events import FORMAT, BattleStarted

SAVED = Path(__file__).parent.parent / "viewer" / "tests" / "battle.jsonl"


def test_saved_recording_still_replays_the_same() -> None:
    """Fail when the rules change but `FORMAT` does not, which would break old saves."""
    events = codec.from_lines(SAVED.read_text(encoding="utf-8"))
    start = events[0]
    assert isinstance(start, BattleStarted)
    assert start.format == FORMAT
    assert replay(events).events == events
