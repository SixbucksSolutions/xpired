"""Build and package the Unreal game, start it, and check a picture of what it shows.

    uv run python unreal/build.py

It needs Windows, Unreal Engine 5.9, and the Microsoft C++ compiler.
The picture, the finished game and the logs are in unreal/Saved, which Git ignores.
"""

import re
import subprocess
import sys
import time
import winreg
from pathlib import Path

from picture import what_is_wrong

UNREAL = Path(__file__).resolve().parent
SAVED = UNREAL / "Saved"
PICTURE = SAVED / "box.png"
BUILD_LOG = SAVED / "build.log"
GAME_LOG = SAVED / "game.log"
GAME = SAVED / "StagedBuilds/Windows/Xpired/Binaries/Win64/Xpired.exe"

VERSION = "5.9"
SECONDS_TO_BUILD = 60 * 60
# The first start on a computer also translates shaders for its graphics chip.
SECONDS_TO_SHOW = 180


def installed_unreal() -> Path:
    """Return the folder of Unreal, from the list in which Unreal looks for it too."""
    if sys.platform != "win32":
        sys.exit("This builds the game on Windows only.")
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, r"SOFTWARE\Epic Games\Unreal Engine\Builds"
        ) as key:
            return Path(str(winreg.QueryValueEx(key, VERSION)[0]))
    except FileNotFoundError:
        sys.exit(f"Unreal Engine {VERSION} is not installed.")


def run(command: list[str | Path], log: Path, seconds: int) -> int:
    """Run a program, write what it prints into a file, and return its exit code."""
    # A file and not a pipe. Unreal starts helpers that go on running after it has ended, and a pipe
    # stays open until the last of them closes it.
    with log.open("wb") as file:
        return subprocess.run(  # noqa: S603  Only the commands in this file get here
            command,
            stdin=subprocess.DEVNULL,
            stdout=file,
            stderr=subprocess.STDOUT,
            timeout=seconds,
            check=False,
        ).returncode


def build() -> None:
    code = run(
        [
            installed_unreal() / "Engine/Build/BatchFiles/RunUAT.bat",
            "BuildCookRun",
            f"-project={UNREAL / 'Xpired.uproject'}",
            "-platform=Win64",
            "-clientconfig=Development",
            "-build",
            "-cook",
            "-stage",
            "-pak",
            "-nop4",
            "-unattended",
            "-utf8output",
        ],
        BUILD_LOG,
        SECONDS_TO_BUILD,
    )
    log = BUILD_LOG.read_text(encoding="utf-8", errors="replace")
    for compiler in sorted(set(re.findall(r"Using (Visual Studio .* toolchain)", log))):
        print(f"Compiler: {compiler}")
    if code:
        sys.exit(f"The build failed. {BUILD_LOG} says why.")


def take_picture() -> None:
    # Otherwise the picture of an earlier build could pass for this one.
    PICTURE.unlink(missing_ok=True)
    code = run(
        [
            GAME,
            f"-Picture={PICTURE}",
            "-windowed",
            "-ResX=1280",
            "-ResY=720",
            "-unattended",
            f"-abslog={GAME_LOG}",
        ],
        SAVED / "game-output.log",
        SECONDS_TO_SHOW,
    )
    if code or not PICTURE.exists():
        sys.exit(f"The game ended with {code} and left no picture. {GAME_LOG} says why.")


def main() -> None:
    SAVED.mkdir(exist_ok=True)
    started = time.monotonic()
    build()
    built = time.monotonic()
    print(f"Built and packaged in {built - started:.0f} seconds.")
    take_picture()
    print(f"Started, and took a picture, in {time.monotonic() - built:.0f} seconds.")
    if wrong := what_is_wrong(PICTURE):
        sys.exit(f"{wrong} See {PICTURE}.")
    print(f"The box is there: {PICTURE}")


if __name__ == "__main__":
    main()
