"""Look at our C++, build and package the Unreal game, and check how it plays and what it shows.

    uv run python unreal/build.py

It needs Windows, Rust, Unreal Engine 5.9, the Microsoft C++ compiler, and the .NET Framework SDK
4.8.1.
The pictures, the finished game and the logs are in unreal/Saved, which Git ignores.
"""

import re
import sys
import time
from pathlib import Path

import battles
import screen
import tidy
from programs import BUILD_TOOL, SAVED, UNREAL, build_library, installed_unreal, run

BUILD_LOG = SAVED / "build.log"

SECONDS_TO_BUILD = 60 * 60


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
    tidy.check(unreal)
    build(unreal)
    built = time.monotonic()
    print(f"Built and packaged in {built - started:.0f} seconds.")
    battles.check()
    screen.check()
    print(f"Checked in {time.monotonic() - built:.0f} seconds.")


if __name__ == "__main__":
    main()
