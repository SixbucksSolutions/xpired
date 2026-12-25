import subprocess
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from picture import what_is_wrong

ROOT = Path(__file__).resolve().parent.parent
SIZE = (320, 180)
LIGHT, MIDDLE, DARK = (230, 110, 30), (170, 75, 20), (100, 40, 10)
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
