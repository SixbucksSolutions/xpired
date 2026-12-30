import json
import re
import runpy
import subprocess
import sys
from pathlib import Path

import pytest

from battles import difference, files_with
from compare import DARK, TEAM_COLORS, WHITE
from contrast import color_of, contrast
from programs import (
    BUILD_TOOL,
    UNREAL,
    installed_unreal,
    just_installed,
    listed_by_older_launcher,
    run,
)
from start import window_on
from view import Point, View, is_in_the_way

ROOT = Path(__file__).resolve().parent.parent
# Bigger ones stay out of the repository. Text of our own is far below that.
LARGEST_FILE = 200_000


GAME_DATA = ROOT / "engine/data/game.json"
STYLES = UNREAL / "Source/Xpired/Styles.cpp"
# What docs/colors.md calls some of them in its table, and what they are called in Styles.h
PINNED = {"Bush or tree": "Bush"}


def colors_in_the_game() -> dict[str, str]:
    header = STYLES.with_suffix(".h").read_text(encoding="utf-8")
    return dict(re.findall(r"constexpr uint32 (\w+) = 0x(\w{6});", header))


def test_every_tile_and_obstacle_has_a_style() -> None:
    data = json.loads(GAME_DATA.read_text(encoding="utf-8"))
    things = [data["parapet"], *data["terrain"], *data["walls"].values(), *data["blocks"].values()]
    source = STYLES.read_text(encoding="utf-8")
    styles = dict(re.findall(r'\{TEXT\("(.+?)"\), \{Colors::(\w+)', source))
    assert {thing["name"] for thing in things} - styles.keys() == set()
    assert set(styles.values()) <= colors_in_the_game().keys()


def test_the_game_has_the_colors_of_the_document() -> None:
    document = (ROOT / "docs/colors.md").read_text(encoding="utf-8")
    pinned = {
        PINNED.get(name, name): color
        for name, color in re.findall(
            r"^\| ([A-Z][a-z ]+?) \| `#(\w{6})` \|", document, re.MULTILINE
        )
    }
    [outline] = re.findall(r"The outline is `#(\w{6})`", document)
    in_the_game = colors_in_the_game()
    assert in_the_game == {**pinned, "Outline": outline}
    names = {"soldiers": "Soldier", "aliens": "Alien"}
    assert {team: in_the_game[name].upper() for team, name in names.items()} == TEAM_COLORS
    assert (outline.upper(), pinned["Text"].upper()) == (DARK, WHITE)


def test_the_contrast_is_that_of_wcag() -> None:
    white, black = color_of("ffffff"), color_of("000000")
    assert contrast(white, black) == contrast(black, white) == pytest.approx(21)
    assert contrast(white, white) == 1
    # This gray is well known, because it is the brightest that still has 4.5 to 1 on white.
    assert contrast(color_of("767676"), white) == pytest.approx(4.54, abs=0.01)


def test_the_window_fills_the_right_half_or_the_whole_monitor() -> None:
    # This one is to the left of the main monitor and lower, and its width is odd.
    monitor = (-1921, 40, 0, 1120)
    half = window_on(monitor, whole=False)
    assert half.startswith("-windowed -ResX=961 -ResY=1080 -WinX=-961 -WinY=40 ")
    whole = window_on(monitor, whole=True)
    assert whole.startswith("-windowed -ResX=1921 -ResY=1080 -WinX=-1921 -WinY=40 ")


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


def write_item(program_data: Path, app: str, folder: Path) -> None:
    """Write what the older launcher keeps for itself about one thing that is installed."""
    file = program_data / f"Epic/EpicGamesLauncher/Data/Manifests/{app}.item"
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps({"AppName": app, "InstallLocation": str(folder)}), encoding="utf-8")


def test_unreal_is_found_in_the_files_of_the_older_launcher(tmp_path: Path) -> None:
    assert just_installed(tmp_path) == []
    # A plugin for Unreal has a file of its own.
    for app in ("UE_5.8", "UE_5.9", "FabPlugin_5.9"):
        write_item(tmp_path, app, tmp_path / app)
    assert just_installed(tmp_path) == [tmp_path / "UE_5.9"]


@pytest.mark.skipif(sys.platform != "win32", reason="Only Windows has a registry")
def test_unreal_is_found_right_after_its_installation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import winreg  # noqa: PLC0415  Only Python on Windows has it

    def nothing_there(*_: object) -> None:
        raise FileNotFoundError

    # The computer that runs this can have Unreal, and the test has to find the one below.
    monkeypatch.setattr(winreg, "OpenKey", nothing_there)
    monkeypatch.setenv("PROGRAMDATA", str(tmp_path))
    old_list = tmp_path / "Epic/UnrealEngineLauncher/LauncherInstalled.dat"
    old_list.parent.mkdir(parents=True)
    old_list.write_text('{"InstallationList": []}', encoding="utf-8")
    with pytest.raises(SystemExit, match="not installed"):
        installed_unreal()
    unreal = tmp_path / "UE_5.9"
    write_item(tmp_path, "UE_5.9", unreal)
    (unreal / BUILD_TOOL).parent.mkdir(parents=True)
    (unreal / BUILD_TOOL).touch()
    assert installed_unreal() == unreal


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
