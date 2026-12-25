"""Build and package the Unreal game, start it, and check a picture of what it shows.

    uv run python unreal/build.py

It needs Windows, Unreal Engine 5.9, the Microsoft C++ compiler, and the .NET Framework SDK 4.8.1.
The picture, the finished game and the logs are in unreal/Saved, which Git ignores.
"""

import json
import os
import re
import subprocess
import sys
import time
from collections.abc import Sequence
from pathlib import Path

from picture import what_is_wrong

UNREAL = Path(__file__).resolve().parent
SAVED = UNREAL / "Saved"
PICTURE = SAVED / "box.png"
BUILD_LOG = SAVED / "build.log"
GAME_LOG = SAVED / "game.log"
GAME = SAVED / "StagedBuilds/Windows/Xpired/Binaries/Win64/Xpired.exe"

VERSION = "5.9"
BUILD_TOOL = "Engine/Build/BatchFiles/RunUAT.bat"
SECONDS_TO_BUILD = 60 * 60
# The first start on a computer also translates shaders for its graphics chip.
SECONDS_TO_SHOW = 180


def installed_unreal() -> Path:
    """Return the folder of Unreal.

    There are two generations of the Epic Games Launcher, and Unreal looks for both. The newer one
    installs for one user, and writes the folder into the registry of that user. The older one keeps
    a list in a file, for everybody on the computer.
    """
    if sys.platform != "win32":
        sys.exit("This builds the game on Windows only.")
    import winreg  # noqa: PLC0415  Only Python on Windows has it

    folders: list[Path] = []
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, r"SOFTWARE\Epic Games\Unreal Engine\Builds"
        ) as key:
            folders.append(Path(str(winreg.QueryValueEx(key, VERSION)[0])))
    except FileNotFoundError:
        pass
    folders += listed_by_older_launcher(Path(os.environ["PROGRAMDATA"]))
    for folder in folders:
        if (folder / BUILD_TOOL).exists():
            return folder
    sys.exit(f"Unreal Engine {VERSION} is not installed.")


def listed_by_older_launcher(program_data: Path) -> list[Path]:
    file = program_data / "Epic/UnrealEngineLauncher/LauncherInstalled.dat"
    if not file.exists():
        return []
    installed = json.loads(file.read_text(encoding="utf-8"))["InstallationList"]
    return [
        Path(each["InstallLocation"]) for each in installed if each["AppName"] == f"UE_{VERSION}"
    ]


def run(command: Sequence[str | Path], log: Path, seconds: int, too_slow: str) -> int:
    """Run a program, write what it prints into a file, and return its exit code.

    When the time is over, stop the program, and end this one with the text `too_slow`.
    """
    # A file and not a pipe. Unreal starts helpers that go on running after it has ended, and a pipe
    # stays open until the last of them closes it.
    with log.open("wb") as file:
        try:
            return subprocess.run(  # noqa: S603  Only the commands in this file get here
                command,
                stdin=subprocess.DEVNULL,
                stdout=file,
                stderr=subprocess.STDOUT,
                timeout=seconds,
                check=False,
            ).returncode
        except subprocess.TimeoutExpired:
            sys.exit(too_slow)


def build(unreal: Path) -> None:
    code = run(
        [
            unreal / BUILD_TOOL,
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
        f"The build took longer than {SECONDS_TO_BUILD // 60} minutes. {BUILD_LOG} says how far it"
        " got. Programs that Unreal has started, such as dotnet and UnrealEditor-Cmd, may still be"
        " running. Wait for them, or end them in the Task Manager, before you build again.",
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
        f"The game took no picture within {SECONDS_TO_SHOW} seconds, and was stopped. {GAME_LOG}"
        " says how far it got.",
    )
    if code or not PICTURE.exists():
        sys.exit(f"The game ended with {code} and left no picture. {GAME_LOG} says why.")


def main() -> None:
    unreal = installed_unreal()
    SAVED.mkdir(exist_ok=True)
    started = time.monotonic()
    build(unreal)
    built = time.monotonic()
    print(f"Built and packaged in {built - started:.0f} seconds.")
    take_picture()
    print(f"Started, and took a picture, in {time.monotonic() - built:.0f} seconds.")
    if wrong := what_is_wrong(PICTURE):
        sys.exit(f"{wrong} See {PICTURE}.")
    print(f"The box is there: {PICTURE}")


if __name__ == "__main__":
    main()
