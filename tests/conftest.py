from collections.abc import Iterator

import pytest
from hypothesis import settings

from twins import both_engines, rust_engine

# How long one try takes says more about what else the computer is doing than about Xpired.
settings.register_profile("xpired", deadline=None)
settings.load_profile("xpired")


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption("--python-only", action="store_true", help="leave the Rust engine out")


@pytest.fixture(autouse=True)
def _in_both_engines(request: pytest.FixtureRequest) -> Iterator[None]:
    with both_engines(None if request.config.getoption("--python-only") else rust_engine):
        yield
