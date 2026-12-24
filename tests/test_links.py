"""Every link in a document leads to a file and a heading that are there."""

import re
import subprocess
from collections import Counter
from collections.abc import Iterator
from pathlib import Path, PurePosixPath
from posixpath import normpath

ROOT = Path(__file__).parent.parent

_FENCED = re.compile(r"^(```|~~~).*?^\1", re.MULTILINE | re.DOTALL)
_CODE = re.compile(r"`[^`\n]+`")
_LINK = re.compile(
    r"""\]\((?:<([^>]*)>|([^)\s]+))  # [Text](address) or [text](<address>)
    |^\[[^\]]+\]:\ (\S+)           # [Text]: address
    |(?:src|srcset|href)="([^"]+)" # HTML
    """,
    re.MULTILINE | re.VERBOSE,
)
_HEADING = re.compile(r"^#{1,6} +(.+?)[ #]*$", re.MULTILINE)
_ON_THE_WEB = re.compile(r"[a-z]+:")


def test_every_link_leads_somewhere() -> None:
    files = _files_of_the_project()
    documents = {name: _read(name) for name in files if name.endswith(".md")}
    broken = list(_broken_links(documents, files))
    assert not broken, "\n".join(broken)


def test_a_broken_link_is_found() -> None:
    documents = {
        "docs/a.md": """# One `thing`, twice
[here](#one-thing-twice) [again](b.md#the-same-2) [folder](../src) [web](https://example.org/#x)
[line](../src/x.py#L3) `[code](gone.md)`
<img src="gone.png"> [gone](gone.md) [no heading](b.md#nothing) [not here](#gone)
[another case](B.md) [two
lines](<gone too.md>)
[later][1]

[1]: gone-as-well.md
""",
        "docs/b.md": "# The same\n\n```\n# Nothing\n```\n\n## The same\n### The same\n",
    }
    broken = [
        "gone.png",
        "gone.md",
        "b.md#nothing",
        "#gone",
        "B.md",
        "gone too.md",
        "gone-as-well.md",
    ]
    assert list(_broken_links(documents, {*documents, "src/x.py"})) == [
        f"docs/a.md: {link}" for link in broken
    ]


def _files_of_the_project() -> set[str]:
    """List what git knows and what is new, by the names that they have on every system."""
    listed = subprocess.run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],  # noqa: S607  Every system has git elsewhere
        cwd=ROOT,
        capture_output=True,
        check=True,
        encoding="utf-8",
    )
    return {name for name in listed.stdout.split("\0") if name and (ROOT / name).exists()}


def _read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def _broken_links(documents: dict[str, str], files: set[str]) -> Iterator[str]:
    """List the links that lead to no file or no heading. Nothing on the web is visited.

    Code is taken out first, because what looks like a link there is none.
    """
    folders = {str(folder) for name in files for folder in PurePosixPath(name).parents}
    headings = {name: _headings(text) for name, text in documents.items()}
    for name, text in documents.items():
        for found in _LINK.finditer(_CODE.sub("", _FENCED.sub("", text))):
            link = next(filter(None, found.groups()))
            if _ON_THE_WEB.match(link):
                continue
            path, _, heading = link.partition("#")
            target = normpath(PurePosixPath(name).parent / path) if path else name
            is_there = target in files | folders
            if not is_there or (heading and heading not in headings.get(target, {heading})):
                yield f"{name}: {link}"


def _headings(text: str) -> set[str]:
    """Return the names that GitHub gives to the headings of a document.

    "What is new?" becomes "what-is-new". A second one with the same text becomes "what-is-new-1".
    """
    names: set[str] = set()
    times: Counter[str] = Counter()
    for heading in _HEADING.findall(_FENCED.sub("", text)):
        words = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading)
        name = re.sub(r"[^\w\- ]", "", words.lower()).replace(" ", "-")
        names.add(f"{name}-{times[name]}" if times[name] else name)
        times[name] += 1
    return names
