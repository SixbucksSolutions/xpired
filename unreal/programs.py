"""Where everything is, and how to start other programs."""

import json
import os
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

VERSION = "5.9"
BUILD_TOOL = "Engine/Build/BatchFiles/RunUAT.bat"


def installed_unreal() -> Path:
    """Return the folder of Unreal.

    There are two generations of the Epic Games Launcher, and Unreal looks for both. The newer one
    installs for one user, and writes the folder into the registry of that user. The older one keeps
    a list in a file, for everybody on the computer. Right after an installation, Unreal can still
    be missing in both. Then it is only in the files that the older launcher keeps for itself, one
    for each thing that is installed.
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
    program_data = Path(os.environ["PROGRAMDATA"])
    folders += listed_by_older_launcher(program_data) + just_installed(program_data)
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


def just_installed(program_data: Path) -> list[Path]:
    """Return the folders in the files that the older launcher keeps for itself."""
    files = sorted(program_data.glob("Epic/EpicGamesLauncher/Data/Manifests/*.item"))
    things = [json.loads(file.read_text(encoding="utf-8")) for file in files]
    return [Path(each["InstallLocation"]) for each in things if each["AppName"] == f"UE_{VERSION}"]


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
