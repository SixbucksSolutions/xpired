"""Start the finished game on the right half of the monitor on which the mouse is.

    uv run python unreal/start.py

The window is as high as the monitor and has no border. build.py builds the game first. Battles are
saved in unreal/Saved/played, which Git ignores, and stay there when the game is built again.
"""

import ctypes
import subprocess
import sys

from programs import GAME, SAVED

# Not "battles", because the checks empty that folder
BATTLES = SAVED / "played"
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


def on_the_right_half(monitor: Rectangle) -> str:
    """Return the options with which Unreal puts its window there."""
    left, top, right, bottom = monitor
    middle = (left + right) // 2
    size = f"-ResX={right - middle} -ResY={bottom - top}"
    return f"-windowed {size} -WinX={middle} -WinY={top} {BORDERLESS}"


def main() -> None:
    if not GAME.exists():
        sys.exit("There is no finished game yet. Build it with: uv run python unreal/build.py")
    window = on_the_right_half(monitor_with_the_mouse())
    # As many pictures as the monitor can show, and no more, so that the computer stays cool
    command = f'"{GAME}" {window} -vsync -Saves="{BATTLES}" -abslog="{LOG}"'
    code = subprocess.run(command, check=False).returncode  # noqa: S603  Our own game
    if code:
        sys.exit(f"The game ended with {code}. {LOG} says why.")


if __name__ == "__main__":
    main()
