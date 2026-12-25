"""Everything in `vendored` is by somebody else. It stays as we found it, and says so."""

import re
from datetime import date
from hashlib import sha256
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PACKAGES = sorted(each.parent for each in (ROOT / "vendored").glob("*/*/README.md"))


def test_every_package_has_a_readme() -> None:
    folders = sorted(each for each in (ROOT / "vendored").glob("*/*") if each.is_dir())
    assert folders
    assert folders == PACKAGES


@pytest.mark.parametrize("package", PACKAGES, ids=lambda package: package.name)
def test_a_package_says_when_we_took_it_and_is_as_we_found_it(package: Path) -> None:
    readme = (package / "README.md").read_text(encoding="utf-8")
    snapshot = re.search(r"^\| Date of our snapshot \| (\S+) \|$", readme, re.MULTILINE)
    assert snapshot
    assert date.fromisoformat(snapshot[1]).isoformat() == snapshot[1]
    assert list(package.glob("LICENSE*"))
    listed = dict(re.findall(r"^\| `([^`]+)` \| `([0-9a-f]{64})` \|$", readme, re.MULTILINE))
    files = {each for each in package.rglob("*") if each.is_file() and each.name != "README.md"}
    found = {
        each.relative_to(package).as_posix(): sha256(each.read_bytes()).hexdigest()
        for each in files
    }
    assert listed == found
    notice = (ROOT / "NOTICE.md").read_text(encoding="utf-8")
    assert f"({package.relative_to(ROOT).as_posix()}/README.md)" in notice
