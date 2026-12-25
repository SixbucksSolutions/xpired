"""Where everything is, and how to start other programs."""

import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

UNREAL = Path(__file__).resolve().parent
SAVED = UNREAL / "Saved"
ENGINE = UNREAL.parent / "engine"
GAME = SAVED / "StagedBuilds/Windows/Xpired/Binaries/Win64/Xpired.exe"
# The first start on a computer also translates shaders for its graphics chip.
SECONDS_TO_PLAY = 180


def run(command: str | Sequence[str | Path], log: Path, seconds: int, too_slow: str) -> int:
    """Run a program, write what it prints into a file, and return its exit code.

    When the time is over, stop the program, and end this one with the text `too_slow`.
    """
    # A file and not a pipe. Unreal starts helpers that go on running after it has ended, and a pipe
    # stays open until the last of them closes it.
    with log.open("wb") as file:
        try:
            return subprocess.run(  # noqa: S603  Only commands from this folder get here
                command,
                stdin=subprocess.DEVNULL,
                stdout=file,
                stderr=subprocess.STDOUT,
                timeout=seconds,
                check=False,
            ).returncode
        except subprocess.TimeoutExpired:
            sys.exit(too_slow)


def play(options: str, log: Path) -> int:
    """Start the finished game, wait until it quits, and return its exit code.

    `options` is one text, because Unreal wants quotes around a value and not around the option:
    `-Saves="a folder"`. Python would write them the other way when it gets a list.
    """
    return run(
        f'"{GAME}" {options} -unattended -abslog="{log}"',
        log.with_suffix(".output.log"),
        SECONDS_TO_PLAY,
        f"The game did not quit within {SECONDS_TO_PLAY} seconds, and was stopped. {log} says how"
        " far it got.",
    )


def build_library(*how: str) -> None:
    """Build the library with the SimMediator."""
    command = ["cargo", "build", "--quiet", "--locked", "--package", "xpired-adapter", *how]
    done = subprocess.run(command, cwd=ENGINE, check=False)  # noqa: S603  The same as above
    if done.returncode:
        sys.exit("The library with the SimMediator was not built. Cargo has said above why.")
