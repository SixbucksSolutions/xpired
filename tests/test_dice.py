import json
from pathlib import Path
from struct import unpack
from typing import Any

import pytest

from xpired.dice import MAX_SEED, block, seed_from_text, seed_to_text

# The Rust engine is tested with the same facts, and `compare_engines.py` compares every other roll.
FACTS: dict[str, Any] = json.loads(
    Path(__file__).with_name("dice.json").read_text(encoding="utf-8")
)


@pytest.mark.parametrize("published", FACTS["published"])
def test_blocks_match_the_published_ones(published: dict[str, Any]) -> None:
    key, nonce = bytes.fromhex(published["key"]), bytes.fromhex(published["nonce"])
    expected = list(unpack("<16I", bytes.fromhex(published["block"])))
    assert block(key, published["counter"], nonce) == expected


@pytest.mark.parametrize("text", FACTS["bad_seeds"])
def test_a_bad_text_is_not_a_seed(text: str) -> None:
    with pytest.raises(ValueError, match="A seed is"):
        seed_from_text(text)


@pytest.mark.parametrize("seed", [0, 1, 2**64, MAX_SEED])
def test_every_seed_has_one_text(seed: int) -> None:
    assert seed_from_text(seed_to_text(seed)) == seed
