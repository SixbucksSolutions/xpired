"""Build and package the Unreal game, and check how it plays and what it shows.

    uv run python unreal/build.py

It needs Windows, Rust, Unreal Engine 5.9, the Microsoft C++ compiler, and the .NET Framework SDK
4.8.1.
The pictures, the finished game and the logs are in unreal/Saved, which Git ignores.
"""

import json
import os
import re
import sys
import time
from pathlib import Path

import battles
import screen
from programs import SAVED, UNREAL, build_library, run

BUILD_LOG = SAVED / "build.log"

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
            # When another copy of the project is built at the same time, this one comes after it.
            "-WaitForUATMutex",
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


def main() -> None:
    unreal = installed_unreal()
    SAVED.mkdir(exist_ok=True)
    started = time.monotonic()
    build_library("--release")
    build(unreal)
    built = time.monotonic()
    print(f"Built and packaged in {built - started:.0f} seconds.")
    battles.check()
    screen.check()
    print(f"Checked in {time.monotonic() - built:.0f} seconds.")


if __name__ == "__main__":
    main()
