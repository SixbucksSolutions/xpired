"""The seeds that comparisons use, which are the same in every run.

We promise that any seed from 0 to 2^256 - 1 works, so these are of every size.
"""

from xpired.dice import MAX_SEED, SEED_BITS, Dice

# The largest number that fits into one byte, and the one after it, then the same for two bytes, for
# three and so on up to 31: 255, 256, 65535, 65536 ... A seed becomes 32 bytes before anything is
# rolled, and seeds that `spread` returns nearly all fill at least 31 of them. They would never show
# a mistake with a shorter one.
WHERE_BYTES_END = tuple(
    seed for bits in range(8, SEED_BITS, 8) for seed in ((1 << bits) - 1, 1 << bits)
)


def spread(count: int) -> list[int]:
    """Return seeds that are evenly spread from 0 to 2^256 - 1, with both ends.

    Ten times as many steps give the same seeds again, with nine others between each two. So 8,001
    seeds have all of 801 others among them, and that is how the long list of compare_fights.py has
    all battles of the short one.
    """
    if count < 2:
        return [0][:count]
    return [MAX_SEED * number // (count - 1) for number in range(count)]


def seeds_for(count: int, first: int | None) -> list[int]:
    """Return seeds from the whole range, or one after another if the first one is given."""
    return spread(count) if first is None else [*range(first, first + count)]


def any_seed(dice: Dice) -> str:
    """Return a seed of any size, as text, which is how a battle saves it."""
    number = 0
    # One roll gives 32 bits. Eight of them, one behind the other, make 256.
    for _ in range(SEED_BITS // 32):
        number = number << 32 | dice.roll(0, (1 << 32) - 1)
    # Every other seed loses some of its bits, so that it can be as short as one that a person
    # types.
    return str(number >> dice.roll(0, SEED_BITS - 1) if dice.roll(0, 1) else number)
