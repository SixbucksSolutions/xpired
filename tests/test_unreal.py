import json
import runpy
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from battles import difference, files_with
from build import listed_by_older_launcher
from picture import what_is_wrong
from programs import UNREAL, run

ROOT = Path(__file__).resolve().parent.parent
SIZE = (320, 180)
# As in the real picture, where the two brighter sides are nearly the same
LIGHT, MIDDLE, DARK = (248, 180, 54), (240, 163, 45), (175, 86, 16)
# A cube seen from above and from a corner: its top, its left side and its right side
TOP = [(160, 40), (210, 62), (160, 84), (110, 62)]
LEFT = [(110, 62), (160, 84), (160, 140), (110, 118)]
RIGHT = [(160, 84), (210, 62), (210, 118), (160, 140)]

type Color = tuple[int, int, int]
# Bigger ones stay out of the repository. Text of our own is far below that.
LARGEST_FILE = 200_000


def saved(
    folder: Path, *sides: tuple[list[tuple[int, int]], Color], around: Color = (0, 0, 0)
) -> Path:
    picture = Image.new("RGB", SIZE, around)
    draw = ImageDraw.Draw(picture)
    for corners, color in sides:
        draw.polygon(corners, fill=color)
    file = folder / "picture.png"
    picture.save(file)
    return file


@pytest.mark.parametrize("around", [(0, 0, 0), (90, 140, 220)])
def test_a_box_passes_on_any_background(tmp_path: Path, around: Color) -> None:
    file = saved(tmp_path, (TOP, LIGHT), (LEFT, MIDDLE), (RIGHT, DARK), around=around)
    assert what_is_wrong(file) is None


def test_a_black_picture_fails(tmp_path: Path) -> None:
    assert what_is_wrong(saved(tmp_path)) == "The picture is black."


def test_a_picture_without_a_box_fails(tmp_path: Path) -> None:
    wrong = what_is_wrong(saved(tmp_path, around=(90, 140, 220)))
    assert wrong is not None
    assert wrong.startswith("0.0% of the picture is orange.")


@pytest.mark.parametrize(
    "colors",
    [
        [(200, 200, 200), (140, 140, 140), (80, 80, 80)],
        [(230, 30, 110), (170, 20, 75), (100, 10, 40)],
    ],
    ids=["gray", "pink"],
)
def test_a_box_in_another_color_fails(tmp_path: Path, colors: list[Color]) -> None:
    wrong = what_is_wrong(saved(tmp_path, *zip([TOP, LEFT, RIGHT], colors, strict=True)))
    assert wrong is not None
    assert wrong.startswith("0.0% of the picture is orange.")


def test_a_picture_full_of_orange_fails(tmp_path: Path) -> None:
    wrong = what_is_wrong(saved(tmp_path, around=LIGHT))
    assert wrong is not None
    assert wrong.startswith("100.0% of the picture is orange.")


def test_a_flat_rectangle_fails(tmp_path: Path) -> None:
    rectangle = [(60, 60), (260, 60), (260, 120), (60, 120)]
    wrong = what_is_wrong(saved(tmp_path, (rectangle, LIGHT)))
    assert wrong == "The orange is a flat rectangle, and not a box seen from a corner."


def test_a_box_without_light_and_shade_fails(tmp_path: Path) -> None:
    wrong = what_is_wrong(saved(tmp_path, (TOP, LIGHT), (LEFT, LIGHT), (RIGHT, LIGHT)))
    assert wrong == "Shades of orange: 1. A box shows 3 sides."


def test_nearly_the_same_shade_does_not_count_as_another_side(tmp_path: Path) -> None:
    nearly_middle = (MIDDLE[0] + 1, MIDDLE[1], MIDDLE[2])
    wrong = what_is_wrong(saved(tmp_path, (TOP, LIGHT), (LEFT, MIDDLE), (RIGHT, nearly_middle)))
    assert wrong == "Shades of orange: 2. A box shows 3 sides."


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
