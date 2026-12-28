"""Start the finished game on the right half of the monitor on which the mouse is.

    uv run python unreal/start.py

The window is as high as the monitor and has no border. build.py builds the game first. Battles are
saved in unreal/Saved/played, which Git ignores, and stay there when the game is built again.

    uv run python unreal/start.py --show hut

This begins with a battle in which there is something to see. `hut`: throw a grenade at a building
with people in it. `last-shot`: shoot at the last alien, who is inside a house. It starts over each
time, and the battles that were played before stay as they are.

    uv run python unreal/start.py --whole-monitor

This takes the whole monitor and not only its right half. On a small one, half is too narrow.
"""

import argparse
import ctypes
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from battles import write_saves
from programs import GAME, SAVED

# Not "battles", because the checks empty that folder
BATTLES = SAVED / "played"
# Only for a battle to show
SHOWN = SAVED / "shown"
TO_SHOW = {"hut": "people-in-a-hut", "last-shot": "last-shot"}
LOG = SAVED / "game.log"
# What Windows calls the nearest monitor, and a program that knows how large each monitor really is
MONITOR_DEFAULTTONEAREST = 2
PER_MONITOR_AWARE_V2 = -4
BORDERLESS = "-ini:Game:[/Script/EngineSettings.GeneralProjectSettings]:bUseBorderlessWindow=True"

type Rectangle = tuple[int, int, int, int]


class Point(ctypes.Structure):
    _fields_ = (("x", ctypes.c_long), ("y", ctypes.c_long))


class MonitorInfo(ctypes.Structure):
    _fields_ = (
        ("size", ctypes.c_ulong),
        ("monitor", ctypes.c_long * 4),
        ("work_area", ctypes.c_long * 4),
        ("flags", ctypes.c_ulong),
    )


def monitor_with_the_mouse() -> Rectangle:
    """Return where the left, upper, right and lower edge of a monitor are, in pixels."""
    if sys.platform != "win32":
        sys.exit("The game runs on Windows only.")
    windows = ctypes.WinDLL("user32", use_last_error=True)
    windows.SetProcessDpiAwarenessContext(ctypes.c_void_p(PER_MONITOR_AWARE_V2))
    windows.MonitorFromPoint.argtypes = (Point, ctypes.c_ulong)
    windows.MonitorFromPoint.restype = ctypes.c_void_p
    windows.GetMonitorInfoW.argtypes = (ctypes.c_void_p, ctypes.POINTER(MonitorInfo))
    mouse, info = Point(), MonitorInfo(size=ctypes.sizeof(MonitorInfo))
    windows.GetCursorPos(ctypes.byref(mouse))
    monitor = windows.MonitorFromPoint(mouse, MONITOR_DEFAULTTONEAREST)
    if not windows.GetMonitorInfoW(monitor, ctypes.byref(info)):
        raise ctypes.WinError(ctypes.get_last_error())
    left, top, right, bottom = info.monitor
    return left, top, right, bottom


def window_on(monitor: Rectangle, *, whole: bool) -> str:
    """Return the options with which Unreal fills the monitor, or only its right half."""
    left, top, right, bottom = monitor
    if not whole:
        left = (left + right) // 2
    size = f"-ResX={right - left} -ResY={bottom - top}"
    return f"-windowed {size} -WinX={left} -WinY={top} {BORDERLESS}"


def write_only(name: str) -> None:
    """Write the save of a battle into an empty folder, so that the game goes on with it."""
    shutil.rmtree(SHOWN, ignore_errors=True)
    with tempfile.TemporaryDirectory() as folder:
        saves = Path(folder) / "saves"
        names, _ = write_saves(saves)
        shutil.copytree(saves / names[name], SHOWN / names[name])


def main() -> None:
    parser = argparse.ArgumentParser(description="Start the finished game.")
    parser.add_argument("--show", choices=TO_SHOW, help="begin with a battle that shows something")
    parser.add_argument(
        "--whole-monitor", action="store_true", help="take the whole monitor, not its right half"
    )
    options = parser.parse_args()
    show = options.show
    if not GAME.exists():
        sys.exit("There is no finished game yet. Build it with: uv run python unreal/build.py")
    window = window_on(monitor_with_the_mouse(), whole=options.whole_monitor)
    if show:
        write_only(TO_SHOW[show])
    # As many pictures as the monitor can show, and no more, so that the computer stays cool
    command = f'"{GAME}" {window} -vsync -Saves="{SHOWN if show else BATTLES}" -abslog="{LOG}"'
    code = subprocess.run(command, check=False).returncode  # noqa: S603  Our own game
    if code:
        sys.exit(f"The game ended with {code}. {LOG} says why.")


if __name__ == "__main__":
    main()
