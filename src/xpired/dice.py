"""The one source of chance in a battle.

This is SplitMix64, a small published generator that is easy to reproduce in any
language: https://prng.di.unimi.it/splitmix64.c
"""

_MASK = (1 << 64) - 1

MAX_SEED = (1 << 32) - 1


class Dice:
    def __init__(self, seed: int) -> None:
        if not 0 <= seed <= MAX_SEED:
            raise ValueError(f"The seed must be from 0 to {MAX_SEED}, not {seed}.")
        self._state = seed

    def _next(self) -> int:
        self._state = (self._state + 0x9E3779B97F4A7C15) & _MASK
        z = self._state
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & _MASK
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & _MASK
        return z ^ (z >> 31)

    def roll(self, low: int, high: int) -> int:
        """Return a whole number from low to high, including both ends."""
        return low + (((self._next() >> 32) * (high - low + 1)) >> 32)
