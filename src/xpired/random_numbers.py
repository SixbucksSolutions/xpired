"""Random numbers that are the same for the same seed, in every language.

This is ChaCha20 as in RFC 8439: https://www.rfc-editor.org/rfc/rfc8439. The Rust sim engine uses a
library for it. This one is written by hand, so that each of them checks the other. Nothing uses it
yet: a battle still gets its rolls from `dice.py`.
"""

import re
from collections.abc import Iterator
from struct import unpack
from typing import Literal

MAX_SEED = (1 << 256) - 1

# What random numbers are for. The same seed gives other numbers for each of these.
type Purpose = Literal["map", "battle"]

_MASK = (1 << 32) - 1
_BLOCKS = 1 << 32
_CONSTANTS = unpack("<4I", b"expand 32-byte k")
# The places that each step mixes: first the columns of a table with 4 by 4 numbers, then its
# diagonals.
_COLUMNS = (0, 4, 8, 12), (1, 5, 9, 13), (2, 6, 10, 14), (3, 7, 11, 15)
_DIAGONALS = (0, 5, 10, 15), (1, 6, 11, 12), (2, 7, 8, 13), (3, 4, 9, 14)
_STEPS = (*_COLUMNS, *_DIAGONALS) * 10

# Python would also read signs, spaces, underscores and the digits of other scripts.
_SEED = re.compile("0|[1-9][0-9]{0,77}")
_BAD_SEED = "The seed must be a whole number from 0 to 2^256 - 1, with nothing but its digits."


def block(key: bytes, counter: int, nonce: bytes) -> list[int]:
    """Return the 16 numbers of one block, each with 32 bits."""
    if not 0 <= counter < _BLOCKS:
        raise OverflowError(f"There is no block {counter}.")
    start = [*_CONSTANTS, *unpack("<8I", key), counter, *unpack("<3I", nonce)]
    state = start.copy()
    for at_a, at_b, at_c, at_d in _STEPS:
        a, b, c, d = state[at_a], state[at_b], state[at_c], state[at_d]
        a = (a + b) & _MASK
        d = _turn(d ^ a, 16)
        c = (c + d) & _MASK
        b = _turn(b ^ c, 12)
        a = (a + b) & _MASK
        d = _turn(d ^ a, 8)
        c = (c + d) & _MASK
        b = _turn(b ^ c, 7)
        state[at_a], state[at_b], state[at_c], state[at_d] = a, b, c, d
    return [(end + first) & _MASK for end, first in zip(state, start, strict=True)]


def _turn(number: int, bits: int) -> int:
    """Move the bits of a number to the left. Those that fall off come back on the right."""
    return (number << bits | number >> (32 - bits)) & _MASK


def numbers(seed: int, purpose: Purpose, first_block: int = 0) -> Iterator[int]:
    """Return one number with 32 bits after another, and raise an error after the last block."""
    key, nonce = seed.to_bytes(32, "little"), purpose.encode().ljust(12, b"\0")
    counter = first_block
    while True:
        yield from block(key, counter, nonce)
        counter += 1


class RandomNumbers:
    """Rolls that are the same for the same seed and purpose."""

    def __init__(self, seed: int, purpose: Purpose) -> None:
        _check(seed)
        self._numbers = numbers(seed, purpose)

    def roll(self, low: int, high: int) -> int:
        """Return a whole number from low to high, including both ends."""
        return low + ((next(self._numbers) * (high - low + 1)) >> 32)


def seed_from_text(text: str) -> int:
    """Read a seed. There is exactly one way to write each."""
    if not _SEED.fullmatch(text):
        raise ValueError(_BAD_SEED)
    seed = int(text)
    _check(seed)
    return seed


def seed_to_text(seed: int) -> str:
    _check(seed)
    return str(seed)


def _check(seed: int) -> None:
    if not 0 <= seed <= MAX_SEED:
        raise ValueError(_BAD_SEED)
