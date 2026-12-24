"""The one source of chance in a battle, and the seeds that it starts from.

This is ChaCha20 as in RFC 8439: https://www.rfc-editor.org/rfc/rfc8439. The bytes of the seed are
the key, the lowest one first, and the nonce says what the numbers are for.
"""

import re
from collections.abc import Iterator
from struct import unpack
from typing import Literal

SEED_BITS = 256
MAX_SEED = (1 << SEED_BITS) - 1

# The same seed gives other numbers for each of these, so whoever knows the map cannot tell the
# rolls of the battle.
type Purpose = Literal["map", "battle"]

# ChaCha20 is a cipher. It turns a key into a long row of numbers that nobody can guess or continue
# without the key, and here they are our dice. With a simpler generator, a small program found the
# seed from six rolls that a player sees, and whoever has the seed knows every roll to come.
# docs/adr/0008-secret-seeds-and-chacha20.md has the decision.
#
# It makes 16 numbers of 32 bits at a time, which is called a block. Each block starts as a table of
# 4 by 4 numbers, and then gets stirred until nothing in it can be recognized:
#
#     constant  constant  constant  constant     0  1  2  3
#     key       key       key       key          4  5  6  7
#     key       key       key       key          8  9 10 11
#     counter   nonce     nonce     nonce       12 13 14 15
#
# The key is the seed, and the nonce is the purpose, "map" or "battle". The counter is the number of
# the block, so that each one comes out different.
#
# One step stirs four places of the table. Eight steps go over the four columns and then the four
# diagonals, on the right by their numbers, and that happens ten times. The constants and the
# amounts to turn by in `block` are from the RFC, and every ChaCha20 uses the same.
#
# Python's numbers never overflow, but those of ChaCha20 have to: `& _MASK` keeps the lowest 32
# bits, as `wrapping_add` on a `u32` does in Rust.
_MASK = (1 << 32) - 1
_BLOCKS = 1 << 32
_CONSTANTS = unpack("<4I", b"expand 32-byte k")
_COLUMNS = (0, 4, 8, 12), (1, 5, 9, 13), (2, 6, 10, 14), (3, 7, 11, 15)
_DIAGONALS = (0, 5, 10, 15), (1, 6, 11, 12), (2, 7, 8, 13), (3, 4, 9, 14)
_STEPS = (*_COLUMNS, *_DIAGONALS) * 10

# There is exactly one way to write each seed. `int` alone would also read signs, spaces,
# underscores and the digits of other scripts.
_SEED = re.compile("0|[1-9][0-9]{0,77}")
_BAD_SEED = "A seed is a whole number from 0 to 2^256 - 1, without anything but its digits."


def block(key: bytes, counter: int, nonce: bytes) -> list[int]:
    """Return the 16 numbers of one block."""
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
    # Every step above can be undone. Adding the table from the start cannot be undone without the
    # key, so nobody can get back from the numbers to the key.
    return [(end + first) & _MASK for end, first in zip(state, start, strict=True)]


def _turn(number: int, bits: int) -> int:
    """Rotate 32 bits to the left. What falls out on the left comes back in on the right."""
    return (number << bits | number >> (32 - bits)) & _MASK


def numbers(seed: int, purpose: Purpose, first_block: int = 0) -> Iterator[int]:
    """Yield the numbers of one block after the other, each from 0 to 2^32 - 1."""
    key, nonce = seed.to_bytes(32, "little"), purpose.encode().ljust(12, b"\0")
    counter = first_block
    while True:
        yield from block(key, counter, nonce)
        counter += 1


class Dice:
    def __init__(self, seed: int, purpose: Purpose) -> None:
        _check(seed)
        self._numbers = numbers(seed, purpose)

    def roll(self, low: int, high: int) -> int:
        """Return a whole number from low to high, including both ends.

        Take 1 to 100. The next number is somewhere from 0 to 2^32 - 1. Times 100 and divided by
        2^32, which is what `>> 32` does, it becomes 0 to 99. So 2^31, right in the middle, gives
        51.

        Every roll uses up one number, even when low and high are the same. Both sim engines have to
        do that alike, or all later rolls would differ.
        """
        return low + ((next(self._numbers) * (high - low + 1)) >> 32)


def seed_from_text(text: str) -> int:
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
