# /// script
# requires-python = ">=3.12"
# ///
"""Run every linter, type checker and test. All of them have to pass before a push (ADR0001).

    uv run check.py

It works on Linux and on Windows. It needs no packages, because it sets up the project itself.
"""

import os
import shlex
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parent
ENGINE = ROOT / "engine"
VIEWER = ROOT / "viewer"

AT_ONCE = 8

# Our C++ and C# for Unreal joins the checks below when it has been put into the style of
# .clang-format. Then this line goes, and what uses it.
NOT_YET = "unreal/Source/"


def cpp(*patterns: str) -> str:
    """Return our files that match, for a command. Git knows them, also those that are still new."""
    found = subprocess.run(  # noqa: S603  Only the patterns in this file get here
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "--", *patterns],  # noqa: S607  Everybody has Git here
        cwd=ROOT,
        capture_output=True,
        encoding="utf-8",
        check=True,
    )
    return shlex.join(
        file
        for file in found.stdout.splitlines()
        if not file.startswith(NOT_YET) and (ROOT / file).exists()
    )


class Check(NamedTuple):
    name: str
    folder: Path
    command: str


CHECKS = (
    Check("Python lint", ROOT, "uv run ruff check ."),
    Check("Python format", ROOT, "uv run ruff format --check ."),
    Check("Python types", ROOT, "uv run pyright --warnings"),
    Check("Python tests", ROOT, "uv run pytest -q -n 6 -m 'not timing'"),
    Check("Rust format", ENGINE, "cargo fmt --all --check"),
    Check(
        "Rust lint",
        ENGINE,
        # The library with which a game in C++ calls the SimMediator has a few lines that only its
        # tests get, and this looks at those too.
        "cargo clippy --quiet --locked --workspace --all-targets"
        " --features xpired-adapter/panics-for-tests -- -D warnings",
    ),
    Check("Rust tests", ENGINE, "cargo test --quiet --locked --workspace"),
    Check(
        "Rust scenes",
        ENGINE,
        # `Rust tests` leaves out the long comparison of what there is to draw with what is true. It
        # takes minutes without `--release`.
        "cargo test --quiet --locked --release --package xpired-scene",
    ),
    Check(
        "Same answers in Python and Rust",
        ROOT,
        "uv run python tests/compare_engines.py --seeds 3 --every 9 --rough 60",
    ),
    Check(
        "Same battles in Python and Rust",
        ROOT,
        "uv run python tests/compare_fights.py --short",
    ),
    Check(
        "Same games in Python and Rust",
        ROOT,
        "uv run python tests/compare_mediator.py --short",
    ),
    Check(
        "Same maps in Python and Rust",
        ROOT,
        # Some places, and some reasons to throw a layout away, take thousands of seeds to come up.
        # With `--partly`, this short run asks only for what is common.
        "uv run python tests/compare_maps.py --seeds 300 --partly",
    ),
    Check(
        "Same battles on every computer",
        ROOT,
        "uv run python tests/check_fingerprints.py",
    ),
    Check(
        "C++ format",
        ROOT,
        f"uv run clang-format --dry-run -Werror {cpp('*.cpp', '*.h', '*.cs')}",
    ),
    Check(
        "C++ lint",
        ROOT,
        # What is in `unreal` needs the headers of Unreal, so it is not here. The compiler looks at
        # this program too, in the tests of the Adapter.
        f"uv run clang-tidy --quiet {cpp('engine/*.cpp')} -- -std=c++20 -Iengine/adapter/include",
    ),
    Check(
        "C++ lint without headers",
        ROOT,
        # Cppcheck goes on when a header is missing, so it can look at the code for Unreal on every
        # computer. The options with `-D` say what the macros of Unreal stand for. It would like to
        # replace most loops by the standard library, but Unreal has containers of its own.
        "uv run cppcheck --quiet --std=c++20 --enable=all --disable=information,missingInclude"
        " --inconclusive --check-level=exhaustive --inline-suppr --suppress=useStlAlgorithm"
        " --error-exitcode=1 -Iengine/adapter/include '-DGENERATED_BODY()=' '-DUCLASS(...)='"
        " '-DUPROPERTY(...)=' '-DUE_LOG(...)=Log(__VA_ARGS__)'"
        f" '-DDEFINE_LOG_CATEGORY_STATIC(...)=' {cpp('*.cpp')}",
    ),
    Check("Viewer lint", VIEWER, "npm run --silent lint"),
    Check("Viewer format", VIEWER, "npm run --silent format:check"),
    Check("Viewer types", VIEWER, "npm run --silent typecheck"),
    Check("Viewer tests", VIEWER, "npm run --silent test"),
)
# This one runs before all the others. Several of them build the finished library and then load it.
# If they began with an empty folder, one of them would build it again while another one uses it,
# and Windows does not allow that.
FINISHED = Check("Finished Rust", ENGINE, "cargo build --quiet --locked --release --workspace")
# How long loading takes can only be measured when nothing else keeps the processors busy. So this
# one runs alone, after all the others.
TIMING = Check("Python timing", ROOT, "uv run pytest -q -m timing")


def environment() -> dict[str, str]:
    """Return the environment for every command, without what was meant for this script only.

    `uv run check.py` gives this script a small environment of its own, and names that in
    VIRTUAL_ENV. The commands start `uv` again, which has to use the environment of the project.
    """
    values = {name: value for name, value in os.environ.items() if name != "VIRTUAL_ENV"}
    # A UV_PYTHON setting elsewhere would override this project's .python-version.
    values["UV_PYTHON"] = (ROOT / ".python-version").read_text(encoding="utf-8").strip()
    return values


def run(folder: Path, command: str) -> tuple[bool, str]:
    program, *arguments = shlex.split(command)
    # Windows starts npm, which is a script there, only by its full name.
    found = shutil.which(program)
    if found is None:
        return False, f"{program} is not installed.\n"
    done = subprocess.run(  # noqa: S603  Only the commands in this file get here
        [found, *arguments],
        cwd=folder,
        env=environment(),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    return done.returncode == 0, done.stdout


def set_up() -> None:
    steps = [(ROOT, "uv sync --quiet")]
    if not (VIEWER / "node_modules").exists():
        steps.append((VIEWER, "npm ci"))
    for folder, command in steps:
        worked, output = run(folder, command)
        if not worked:
            sys.exit(f"{output}Could not set up the project: {command}")


def say(text: str) -> None:
    """Print a line in UTF-8, because tools print marks that Windows has no room for otherwise."""
    sys.stdout.buffer.write(f"{text}\n".encode())
    sys.stdout.buffer.flush()


def passes(check: Check) -> bool:
    passed, output = run(check.folder, check.command)
    # One call, so that two checks that end together do not mix their lines.
    say(f"{check.name}: {'Passed' if passed else f'Failed\n{output}'}")
    return passed


def main() -> None:
    set_up()
    results = [passes(FINISHED)]
    # A thread is enough for each check, because all it does is to start a program and wait for it.
    # The work is done in that program.
    with ThreadPoolExecutor(AT_ONCE) as pool:
        running = [pool.submit(passes, check) for check in CHECKS]
        results += [each.result() for each in as_completed(running)]
    results.append(passes(TIMING))
    failed = results.count(False)
    say(f"{failed} of {len(results)} checks failed." if failed else "Every check passed.")
    sys.exit(failed > 0)


if __name__ == "__main__":
    main()
