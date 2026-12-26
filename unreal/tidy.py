"""Let clang-tidy look at our C++ for Unreal. It needs the headers of Unreal, so check.py cannot.

unreal/build.py does this before it builds the game. To do only this:

    uv run python unreal/tidy.py
"""

import json
import os
import re
import subprocess
import sys
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from programs import SAVED, UNREAL, installed_unreal, run

SOURCE = UNREAL / "Source"
FOLDER = SAVED / "tidy"
LOG = SAVED / "tidy.log"
SECONDS_TO_LIST = 10 * 60

# What Unreal tells the Microsoft compiler, and clang-tidy has to know too: `/I` and `/external:I`
# name a folder with headers, `/D` a macro, and `/FI` a header that comes before everything else.
# All other options are about warnings or about how fast the finished code is.
OPTION = re.compile(r"/(external:I|I|D|FI)(.*)")


def words(text: str) -> list[str]:
    """Split a command where it has spaces outside of quotes, and leave out the quotes."""
    return [word.replace('"', "") for word in re.findall(r'(?:[^\s"]|"[^"]*")+', text)]


def options_in(text: str) -> Iterator[str]:
    """Return every option, also those in the files that a command names with an `@`."""
    for word in words(text):
        if word.startswith("@"):
            yield from options_in(Path(word[1:]).read_text(encoding="utf-8-sig"))
        else:
            yield word


def for_clang(command: str, folder: Path) -> list[str]:
    """Turn a command for the Microsoft compiler into one that clang-tidy understands."""
    # Without exceptions and without types at run time, as Unreal does it
    result = ["clang-cl", "/TP", "/std:c++20", "/GR-"]
    options = options_in(command)
    for option in options:
        found = OPTION.fullmatch(option)
        if not found:
            continue
        kind, value = found.groups()
        # The value may come after a space.
        value = value or next(options)
        if kind in {"D", "FI"}:
            result.append(f"/{kind}{value}")
            continue
        headers = (folder / value).resolve()
        # Unreal lists folders that it would write headers into if there were any.
        if headers.is_dir():
            # `/imsvc` says that the headers are somebody else's, so nobody hears of warnings there.
            ours = headers.is_relative_to(SOURCE)
            result += [f"/I{headers}"] if ours else ["/imsvc", str(headers)]
    return result


def write_commands(unreal: Path) -> list[str]:
    """Write how each of our files is compiled, and return the files."""
    FOLDER.mkdir(parents=True, exist_ok=True)
    code = run(
        [
            unreal / "Engine/Build/BatchFiles/Build.bat",
            "-Mode=GenerateClangDatabase",
            f"-Project={UNREAL / 'Xpired.uproject'}",
            "Xpired",
            "Win64",
            "Development",
            # Otherwise, Unreal looks for Clang, which nobody needs to install for this.
            "-Compiler=VisualStudio2026",
            f"-Include={SOURCE}\\...",
            f"-OutputDir={FOLDER}",
            "-OutputFilename=microsoft.json",
            "-WaitMutex",
        ],
        LOG,
        SECONDS_TO_LIST,
        f"Unreal took longer than {SECONDS_TO_LIST // 60} minutes to say how it compiles our files."
        f" {LOG} says how far it got.",
    )
    if code:
        sys.exit(f"Unreal did not say how it compiles our files. {LOG} says why.")
    listed = json.loads((FOLDER / "microsoft.json").read_text(encoding="utf-8"))
    commands = [
        {
            "file": each["file"],
            "directory": each["directory"],
            "arguments": [
                *for_clang(each["command"], Path(each["directory"])),
                each["file"],
            ],
        }
        for each in listed
    ]
    (FOLDER / "compile_commands.json").write_text(json.dumps(commands), encoding="utf-8")
    return [each["file"] for each in listed]


def reports(file: str) -> str:
    """Return what clang-tidy reports in a file, or nothing."""
    done = subprocess.run(  # noqa: S603  Only our own files get here
        [Path(sys.executable).with_name("clang-tidy"), "--quiet", "-p", str(FOLDER), file],
        capture_output=True,
        encoding="utf-8",
        check=False,
    )
    return done.stdout + done.stderr if done.returncode else ""


def check(unreal: Path) -> None:
    files = write_commands(unreal)
    missing = {path.name for path in SOURCE.rglob("*.cpp")} - {Path(file).name for file in files}
    if missing:
        sys.exit(f"clang-tidy would not see {', '.join(sorted(missing))}.")
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        found = "".join(pool.map(reports, files))
    if found:
        sys.exit(f"{found}clang-tidy found something in our C++ for Unreal.")
    print(f"clang-tidy found nothing in {len(files)} files.")


if __name__ == "__main__":
    check(installed_unreal())
