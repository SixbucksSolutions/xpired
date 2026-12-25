"""Take pictures of the game at some moments, and check the colors in them.

Everything else reads from the game where its things are. Only a picture shows what light and shade
make of them, and whether the camera sees them at all. The pictures are also for people. A program
cannot say whether somebody understands a picture at a glance.
"""

from collections.abc import Callable, Iterator
from math import dist
from pathlib import Path
from random import Random
from statistics import median_low
from typing import NamedTuple

from PIL import Image

from colors import Color, apart
from compare import TEAM, TILE, ScreenError, Thing, expect, level_of, middle_of
from outside import Outside
from player import click_on_unit, solid_boxes
from view import Point, View, clear_view, is_in_the_way

# As in Looks.h
TEAM_COLORS: dict[str, Color] = {"soldiers": (0x1F, 0x8B, 0xFF), "aliens": (0xFF, 0x1F, 0xC7)}
# How far a color may be from that of its team, and how close another thing may come to that. The
# numbers are from `apart`.
SAME, OTHER = 0.08, 0.1
# Pixels around the point that is looked at
AROUND = 4
# Text above somebody can cover what is behind it.
TEXT_ABOVE = 235
TEXT_SIZE = (110, 30)
# In every corner that has text of its own
TEXT_TOP, TEXT_BOTTOM = 150, 60
HIGHEST = 9


class Moment(NamedTuple):
    name: str
    battle_id: str
    known: int
    scene: Thing
    # Who is in the middle
    unit: Thing
    view: View


def near(unit: Thing, scene: Thing, kinds: set[str], tiles: float) -> int:
    """Count the obstacles of some kinds near a unit, on its floor. No kinds means all of them."""
    count = 0
    for obstacle in scene["obstacles"]:
        x, y, level = (obstacle["edge"] or obstacle["tiles"][0])[:3]
        is_near = level == unit["at"][2] and dist((x, y), unit["at"][:2]) <= tiles
        count += is_near and (not kinds or obstacle["kind"] in kinds)
    return count


def enemies(unit: Thing, scene: Thing, tiles: float) -> int:
    return sum(
        other["team"] != unit["team"] and dist(other["at"], unit["at"]) <= tiles
        for other in scene["units"]
        if not other["is_dead"]
    )


def beside_bushes(unit: Thing, scene: Thing) -> float:
    return (unit["team"] != TEAM) * near(unit, scene, {"bush", "hedge", "tree"}, 2.5)


def upstairs(unit: Thing, scene: Thing) -> float:
    return (unit["team"] == TEAM and unit["at"][2] > 0) * (1 + near(unit, scene, set(), 3))


def inside(unit: Thing, scene: Thing) -> float:
    above = [*unit["at"][:2], 1]
    has_roof = any(tile["at"] == above for tile in scene["tiles"])
    is_there = unit["team"] == TEAM and unit["at"][2] == 0 and has_roof
    return is_there * (1 + near(unit, scene, set(), 3))


def on_a_hill(unit: Thing, scene: Thing) -> float:
    is_there = unit["at"][2] == 0 and unit["height"] > 0
    return is_there * (unit["height"] + enemies(unit, scene, 9))


def in_a_fight(unit: Thing, scene: Thing) -> float:
    if unit["team"] != TEAM or not enemies(unit, scene, 6):
        return 0
    return enemies(unit, scene, 6) + near(unit, scene, set(), 1.5) / 10


# Each says how good a moment is for its picture, or 0 when it is none.
SCORES: dict[str, Callable[[Thing, Thing], float]] = {
    "bushes": beside_bushes,
    "upstairs": upstairs,
    "inside": inside,
    "hill": on_a_hill,
    "fight": in_a_fight,
}


def find_moments(library: Outside, loads: list[Thing]) -> Iterator[Moment]:
    """Look for the best moment for each picture in some finished battles.

    `loads` has the request that loads each of them.
    """
    best: dict[str, tuple[float, str, int, Thing, Thing]] = {}
    for load in loads:
        battle_id = library.answer("load", **load)["battle_id"]
        about = {"battle_id": battle_id, "team": TEAM}
        last = library.answer("update", **about, known=0)["known"]
        # Moments right after each other look nearly the same.
        for known in range(1, last + 1, 5):
            scene = library.answer("scene", **about, known=known)["scene"]
            for unit in scene["units"]:
                for name, score_of in SCORES.items():
                    score = 0 if unit["is_dead"] else score_of(unit, scene)
                    if score > best.get(name, (0,))[0]:
                        best[name] = (score, battle_id, known, scene, unit)
    choose = Random(1)  # noqa: S311  Always the same choices
    for name in SCORES:
        if name not in best:
            raise ScreenError(f"no battle has a moment for the picture {name!r}")
        _, battle_id, known, scene, unit = best[name]
        others = [
            box for on, box in solid_boxes(scene, unit["at"][2]) if on != {"unit": unit["id"]}
        ]
        view = clear_view(click_on_unit(unit).at, others, choose, (1500, 1900))
        if view is None:
            raise ScreenError(f"nobody can see the middle of the picture {name!r}")
        yield Moment(name, battle_id, known, scene, unit, view)


def steps_for(moment: Moment, begin: Thing, file: Path) -> list[Thing]:
    """Return what the game has to do for a picture."""
    level = moment.unit["at"][2]
    floors = [{"key": "PageDown"}] * HIGHEST + [{"key": "PageUp"}] * level
    show = [{"begin": begin}, {"show_at": moment.known}, {"look": moment.view.as_step()}]
    return [*show, *floors, {"picture": file.as_posix()}]


def color_at(picture: Image.Image, x: float, y: float) -> Color:
    """Return the color around a pixel, without any that is rare there."""
    across, down = round(x), round(y)
    part = picture.crop((across - AROUND, down - AROUND, across + AROUND + 1, down + AROUND + 1))
    data = part.tobytes()
    red, green, blue = (median_low(data[start::3]) for start in range(3))
    return red, green, blue


def points_to_check(scene: Thing) -> Iterator[tuple[Thing, str | None, str, Point]]:
    """Return a point on each thing that somebody can click, with its team if it has one."""
    for unit in scene["units"]:
        if not unit["is_dead"]:
            click = click_on_unit(unit)
            yield click.on, unit["team"], unit["name"], click.at
    for obstacle in scene["obstacles"]:
        for at in obstacle["tiles"]:
            top = max(obstacle["top"], obstacle["foot"] + 1)
            x, y, z = middle_of(at, (obstacle["foot"] + top) / 2)
            yield {"obstacle": obstacle["id"]}, None, obstacle["kind"], (x, y, z)


def is_under_text(x: float, y: float, view: View, scene: Thing, size: tuple[int, int]) -> bool:
    if y < TEXT_TOP or y > size[1] - TEXT_BOTTOM:
        return True
    for each in [*scene["units"], *scene["markers"]]:
        across, along, up = middle_of(each["at"], each["height"])
        at = view.on_screen((across, along, up + TEXT_ABOVE), size)
        if at and abs(at[0] - x) < TEXT_SIZE[0] and abs(at[1] - y) < TEXT_SIZE[1]:
            return True
    return False


def check_picture(file: Path, moment: Moment) -> int:
    """Check the color of everything that a picture has to show. Return how many units it shows."""
    with Image.open(file) as opened:
        picture = opened.convert("RGB")
    highest = moment.unit["at"][2]
    boxes = list(solid_boxes(moment.scene, highest))
    camera = moment.view.camera()
    for link in moment.scene["links"]:
        # A click goes through a ladder, but it covers what is behind it.
        ends = [middle_of(link[end]["at"], link[end]["height"]) for end in ("a", "b")]
        (west, east), (north, south), (foot, top) = (
            sorted(each) for each in zip(*ends, strict=True)
        )
        wide = TILE / 2
        low, high = (west - wide, north - wide, foot), (east + wide, south + wide, top)
        boxes.append((link, (low, high)))
    units = 0
    hidden = {
        thing["id"] for thing in moment.scene["obstacles"] if level_of("obstacles", thing) > highest
    }
    for on, team, name, point in points_to_check(moment.scene):
        at = moment.view.on_screen(point, picture.size)
        if on.get("obstacle") in hidden or not at:
            continue
        if is_under_text(*at, moment.view, moment.scene, picture.size):
            continue
        if any(is_in_the_way(box, camera, point) for other, box in boxes if other != on):
            continue
        seen = color_at(picture, *at)
        for each, color in TEAM_COLORS.items():
            distance = apart(seen, color)
            where = f"{file} shows {name} at {at[0]:.0f}, {at[1]:.0f} in the color {seen}"
            if each == team:
                expect(distance <= SAME, f"{where}, and that is not the color of {team}")
                units += 1
            else:
                expect(distance >= OTHER, f"{where}, and that looks like one of the {each}")
    expect(units, f"{file} does not show anybody")
    return units
