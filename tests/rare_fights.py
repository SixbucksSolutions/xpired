"""Small battles written by hand, for what hardly ever happens by itself."""

from collections.abc import Iterator, Sequence

from xpired.events import BattleStarted, Order


def rare_fights() -> Iterator[tuple[str, BattleStarted, Sequence[Order]]]:
    yield from ()
