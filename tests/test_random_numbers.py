import json
from collections import Counter
from itertools import islice
from pathlib import Path
from struct import unpack
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st

from xpired.random_numbers import (
    MAX_SEED,
    Purpose,
    RandomNumbers,
    block,
    numbers,
    seed_from_text,
    seed_to_text,
)

# engine/tests/rules/random_numbers.rs has the same facts.
FACTS: dict[str, Any] = json.loads(
    Path(__file__).with_name("random_numbers.json").read_text(encoding="utf-8")
)
LAST_BLOCK = 2**32 - 1


def read_numbers(digits: str) -> list[int]:
    return list(unpack(f"<{len(digits) // 8}I", bytes.fromhex(digits)))


@pytest.mark.parametrize("published", FACTS["published"])
def test_blocks_match_the_published_ones(published: dict[str, Any]) -> None:
    key, nonce = bytes.fromhex(published["key"]), bytes.fromhex(published["nonce"])
    assert block(key, published["counter"], nonce) == read_numbers(published["block"])


@pytest.mark.parametrize("stream", FACTS["streams"])
def test_seeds_give_the_numbers_of_openssl(stream: dict[str, Any]) -> None:
    expected = read_numbers(stream["numbers"])
    found = numbers(seed_from_text(stream["seed"]), stream["purpose"], stream["first_block"])
    assert list(islice(found, len(expected))) == expected


@pytest.mark.parametrize("purpose", ["map", "battle"])
def test_a_roll_uses_one_number(purpose: Purpose) -> None:
    random, plain = RandomNumbers(5, purpose), numbers(5, purpose, first_block=0)
    for _ in range(40):
        assert random.roll(0, 2**32 - 1) == next(plain)
        assert random.roll(-20, 79) == -20 + next(plain) * 100 // 2**32


def test_the_numbers_never_start_over() -> None:
    last = numbers(1, "battle", LAST_BLOCK)
    assert len(list(islice(last, 16))) == 16
    with pytest.raises(OverflowError):
        next(last)


@given(st.integers(0, MAX_SEED), st.integers(-50, 50), st.integers(0, 100))
def test_rolls_stay_in_range(seed: int, low: int, spread: int) -> None:
    random = RandomNumbers(seed, "battle")
    assert all(low <= random.roll(low, low + spread) <= low + spread for _ in range(20))


@pytest.mark.parametrize("purpose", ["map", "battle"])
@pytest.mark.parametrize(("low", "high"), [(1, 100), (2, 4), (7, 7)])
def test_neighboring_seeds_roll_every_number_about_equally_often(
    purpose: Purpose, low: int, high: int
) -> None:
    every = [RandomNumbers(seed, purpose) for seed in range(3_000)]
    rolls = Counter(each.roll(low, high) for each in every for _ in range(20))
    assert set(rolls) == set(range(low, high + 1))
    average = rolls.total() / len(rolls)
    assert all(0.8 * average < count < 1.2 * average for count in rolls.values())


@given(st.integers(0, MAX_SEED))
def test_every_seed_has_one_text(seed: int) -> None:
    assert seed_from_text(seed_to_text(seed)) == seed


@pytest.mark.parametrize("text", FACTS["bad_seeds"])
def test_a_bad_text_is_not_a_seed(text: str) -> None:
    with pytest.raises(ValueError, match="seed must be"):
        seed_from_text(text)


@pytest.mark.parametrize("seed", [-1, MAX_SEED + 1])
def test_a_seed_out_of_range_is_refused(seed: int) -> None:
    with pytest.raises(ValueError, match="seed must be"):
        RandomNumbers(seed, "map")
    with pytest.raises(ValueError, match="seed must be"):
        seed_to_text(seed)
