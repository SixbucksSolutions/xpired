"""The seeds that comparisons use, which are the same in every run.

We promise that any seed from 0 to 2^256 - 1 works, so these are of every size.
"""

from xpired.dice import MAX_SEED, SEED_BITS, Dice

# The largest numbers with one byte, two bytes and so on, and the next ones after them. Evenly
# spread seeds are nearly all huge, so they never find a mistake with one that has fewer bytes.
WHERE_BYTES_END = tuple(
    seed for bits in range(8, SEED_BITS, 8) for seed in ((1 << bits) - 1, 1 << bits)
)


def spread(count: int) -> list[int]:
    """Return seeds that are evenly spread from 0 to 2^256 - 1, with both of these.

    Ten times as many steps give the same seeds again, with nine others in between. So 8,001 seeds
    have all of 801 others among them.
    """
    if count < 2:
        return [0][:count]
    return [MAX_SEED * number // (count - 1) for number in range(count)]


def seeds_for(count: int, first: int | None) -> list[int]:
    """Return seeds from the whole range, or one after another if the first one is given."""
    return spread(count) if first is None else [*range(first, first + count)]


def any_seed(dice: Dice) -> str:
    """Return a seed of any size, as a battle saves it."""
    number = 0
    for _ in range(SEED_BITS // 32):
        number = number << 32 | dice.roll(0, (1 << 32) - 1)
    # Every other one is shorter, down to what a person might type.
    return str(number >> dice.roll(0, SEED_BITS - 1) if dice.roll(0, 1) else number)
