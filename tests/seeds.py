"""The seeds that comparisons use, which are the same in every run.

We promise that any seed from 0 to 2^256 - 1 works, so these are of every size.
"""

from xpired.dice import MAX_SEED, SEED_BITS, Dice

WHERE_BYTES_END = tuple(
    seed for bits in range(8, SEED_BITS, 8) for seed in ((1 << bits) - 1, 1 << bits)
)


def spread(count: int) -> list[int]:
    if count < 2:
        return [0][:count]
    return [MAX_SEED * number // (count - 1) for number in range(count)]


def seeds_for(count: int, first: int | None) -> list[int]:
    return spread(count) if first is None else [*range(first, first + count)]


def any_seed(dice: Dice) -> str:
    number = 0
    for _ in range(SEED_BITS // 32):
        number = number << 32 | dice.roll(0, (1 << 32) - 1)
    return str(number >> dice.roll(0, SEED_BITS - 1) if dice.roll(0, 1) else number)
