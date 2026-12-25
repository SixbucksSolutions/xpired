"""Build and package the Unreal game, start it, and check what it shows and how it plays.

    uv run python unreal/build.py

It needs Windows, Rust, Unreal Engine 5.9, the Microsoft C++ compiler, and the .NET Framework SDK
4.8.1.
The picture, the finished game and the logs are in unreal/Saved, which Git ignores.
"""

import json
import os
import re
import sys
import time
from pathlib import Path

import battles
from picture import what_is_wrong
from programs import SAVED, UNREAL, build_library, play, run

PICTURE = SAVED / "box.png"
BUILD_LOG = SAVED / "build.log"
GAME_LOG = SAVED / "game.log"

VERSION = "5.9"
BUILD_TOOL = "Engine/Build/BatchFiles/RunUAT.bat"
SECONDS_TO_BUILD = 60 * 60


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
    code = play(f'-Picture="{PICTURE}" -windowed -ResX=1280 -ResY=720', GAME_LOG)
    if code or not PICTURE.exists():
        sys.exit(f"The game ended with {code} and left no picture. {GAME_LOG} says why.")


def main() -> None:
    unreal = installed_unreal()
    SAVED.mkdir(exist_ok=True)
    started = time.monotonic()
    build_library("--release")
    build(unreal)
    built = time.monotonic()
    print(f"Built and packaged in {built - started:.0f} seconds.")
    take_picture()
    print(f"Started, and took a picture, in {time.monotonic() - built:.0f} seconds.")
    if wrong := what_is_wrong(PICTURE):
        sys.exit(f"{wrong} See {PICTURE}.")
    print(f"The box is there: {PICTURE}")
    battles.check()


if __name__ == "__main__":
    main()
