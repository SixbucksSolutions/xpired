"""Which rules of the linter each package in Rust follows, and that only the Adapter may use `unsafe`."""

import tomllib
from pathlib import Path
from typing import Any

ENGINE = Path(__file__).parent.parent / "engine"


def _read(folder: Path) -> dict[str, Any]:
    return tomllib.loads((folder / "Cargo.toml").read_text(encoding="utf-8"))


def test_only_the_adapter_may_use_unsafe() -> None:
    root = _read(ENGINE)
    everybody = root["workspace"]["lints"]
    assert everybody["rust"]["unsafe_code"] == "forbid"
    packages = {name: _read(ENGINE / name) for name in root["workspace"]["members"]}
    adapter = packages.pop("adapter")
    for package in (root, *packages.values()):
        assert package["lints"] == {"workspace": True}, package["package"]["name"]
    # Cargo has no way to take these rules and change one, so the Adapter has a copy.
    everybody["rust"]["unsafe_code"] = "deny"
    assert adapter["lints"] == everybody
