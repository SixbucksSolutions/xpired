import json
import re
import runpy
import subprocess
import sys
from pathlib import Path

import pytest

from battles import difference, files_with
from build import listed_by_older_launcher
from colors import Color, apart
from pictures import TEAM_COLORS
from programs import UNREAL, run
from view import Point, View, is_in_the_way

ROOT = Path(__file__).resolve().parent.parent
# Bigger ones stay out of the repository. Text of our own is far below that.
LARGEST_FILE = 200_000


GAME_DATA = ROOT / "engine/data/game.json"
LOOKS = UNREAL / "Source/Xpired/Looks.cpp"


def looks() -> dict[str, Color]:
    """Return the color of every kind of tile and obstacle, as the game in Unreal draws it."""
    source = LOOKS.read_text(encoding="utf-8")
    found = re.findall(r'\{TEXT\("(.+?)"\), \{0x(\w{6})', source)
    return {name: rgb(color) for name, color in found}


def rgb(color: str) -> Color:
    red, green, blue = bytes.fromhex(color)
    return red, green, blue


def test_every_tile_and_obstacle_has_a_look() -> None:
    data = json.loads(GAME_DATA.read_text(encoding="utf-8"))
    things = [data["parapet"], *data["terrain"], *data["walls"].values(), *data["blocks"].values()]
    kinds = {thing["name"] for thing in things}
    assert kinds - looks().keys() == set()


def test_nothing_on_the_map_looks_like_one_of_a_team() -> None:
    header = LOOKS.with_suffix(".h").read_text(encoding="utf-8")
    for team, color in TEAM_COLORS.items():
        assert f"{team.capitalize()} = 0x{bytes(color).hex()}" in header
        close = {name for name, other in looks().items() if apart(color, other) < 0.12}
        assert close == set(), team
    assert apart(*TEAM_COLORS.values()) > 0.3


def test_a_tint_is_the_same_in_light_and_shade() -> None:
    assert apart((255, 0, 0), (0, 255, 0)) == pytest.approx(0.46, abs=0.01)
    assert apart((90, 160, 40), (90, 160, 40)) == 0
    assert apart((200, 200, 200), (30, 30, 30)) < 0.001


def test_a_view_shows_its_middle_in_the_middle() -> None:
    view = View((500, 700, 40), 30, 35, 1200)
    assert view.on_screen((500, 700, 40), (1280, 720)) == pytest.approx((640, 360))
    # The camera looks from the southwest, because Y grows to the south.
    higher = view.on_screen((500, 700, 140), (1280, 720))
    assert higher is not None
    assert higher[0] == pytest.approx(640)
    assert higher[1] < 360
    assert view.on_screen(view.camera(), (1280, 720)) is None


@pytest.mark.parametrize(
    ("end", "expected"),
    [((10, 0, 0), True), ((3, 0, 0), False), ((10, 9, 0), False), ((0, 0, 5), False)],
    ids=["through it", "ends before it", "past it", "another way"],
)
def test_a_box_is_in_the_way(end: Point, expected: bool) -> None:  # noqa: FBT001  The table says it
    assert is_in_the_way(((4, -1, -1), (6, 1, 1)), (0, 0, 0), end) == expected


def test_the_command_says_that_it_needs_windows(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "platform", "linux")
    # Now importing it fails, as it does on every other system.
    monkeypatch.setitem(sys.modules, "winreg", None)
    with pytest.raises(SystemExit, match=r"This builds the game on Windows only\."):
        runpy.run_path(str(ROOT / "unreal/build.py"), run_name="__main__")


def test_the_list_of_the_older_launcher_is_read(tmp_path: Path) -> None:
    assert listed_by_older_launcher(tmp_path) == []
    file = tmp_path / "Epic/UnrealEngineLauncher/LauncherInstalled.dat"
    file.parent.mkdir(parents=True)
    installed = [
        {"AppName": "UE_5.8", "InstallLocation": "D:/Epic/UE_5.8"},
        {"AppName": "UE_5.9", "InstallLocation": "D:/Epic/UE_5.9"},
        {"AppName": "UE_5.9_Samples", "InstallLocation": "D:/Epic/Samples"},
    ]
    file.write_text(json.dumps({"InstallationList": installed}), encoding="utf-8")
    assert listed_by_older_launcher(tmp_path) == [Path("D:/Epic/UE_5.9")]


def test_a_program_that_takes_too_long_ends_with_a_sentence(tmp_path: Path) -> None:
    forever = [sys.executable, "-c", "import time; time.sleep(60)"]
    with pytest.raises(SystemExit, match=r"^It took too long\.$"):
        run(forever, tmp_path / "log", 1, "It took too long.")


@pytest.mark.parametrize(
    ("inside", "outside", "expected"),
    [
        (["same", "1 2 3"], ["same", "1 2 3"], None),
        (["same", "1 2 3"], ["same", "1 5 3"], "Answer 2, letter 3: '1 2 3' in the game, and"),
        (["longer"], ["long"], "Answer 1, letter 5: 'longer' in the game, and 'long' outside."),
        (["same"], ["same", "more"], "1 answers in the game, and 2 outside."),
    ],
    ids=["the same", "another letter", "shorter", "one answer missing"],
)
def test_the_first_difference_is_found(
    inside: list[str], outside: list[str], expected: str | None
) -> None:
    for one, other in [(inside, outside), (outside, inside)]:
        assert (difference(one, other) is None) == (expected is None)
    if expected:
        assert str(difference(inside, outside)).startswith(expected)


def test_a_seed_is_found_in_both_encodings_and_in_any_folder(tmp_path: Path) -> None:
    folder = tmp_path / "deep" / "Kämpfe"
    folder.mkdir(parents=True)
    (folder / "a").write_bytes(b"\xff\x00seed 8461")
    (tmp_path / "b").write_text("seed 8461", encoding="utf-16")
    (tmp_path / "c").write_text("seed 846 1", encoding="utf-8")
    assert files_with("8461", tmp_path) == [tmp_path / "b", folder / "a"]


def test_only_one_file_reads_the_command_line() -> None:
    """That one knows that a Shipping build has no options."""
    sources = sorted((UNREAL / "Source").rglob("*.*"))
    reads = [file.name for file in sources if "CommandLine" in file.read_text(encoding="utf-8")]
    assert reads == ["TestOption.h"]


def test_the_unreal_project_is_only_small_text() -> None:
    """Large files make every copy of the repository slow, and Git never forgets one."""
    listed = subprocess.run(
        ["git", "ls-files", "-z", "unreal"],  # noqa: S607  Git is wherever this computer has it
        cwd=ROOT,
        capture_output=True,
        encoding="utf-8",
        check=True,
    ).stdout
    files = [ROOT / name for name in listed.split("\0") if name]
    assert files
    for file in files:
        data = file.read_bytes()
        assert len(data) <= LARGEST_FILE, f"{file} is too large"
        assert b"\0" not in data, f"{file} is not text"
