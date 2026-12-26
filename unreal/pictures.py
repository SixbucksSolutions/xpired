"""Take pictures of the game at some moments, and check in them how easy it is to see everything.

Everything else reads from the game where its things are. Only a picture shows whether the camera
sees them at all, and in which color. docs/colors.md says how much contrast is needed. The pictures
are also for people. A program cannot say whether somebody understands a picture at a glance.
"""

from collections import Counter
from collections.abc import Callable, Iterator
from functools import partial
from itertools import dropwhile, islice, product
from math import cos, dist, radians, sin
from pathlib import Path
from random import Random
from typing import NamedTuple

from PIL import Image

from compare import (
    TEAM,
    TEAM_COLORS,
    TILE,
    WHITE,
    ScreenError,
    Thing,
    expect,
    level_of,
    lines_of,
    middle_of,
)
from contrast import HIGHEST_CONTRAST, Color, color_of, contrast, luminance
from outside import Outside
from player import BELLY, solid_boxes
from view import Point, View, clear_view, is_in_the_way

# Left, top, right and bottom, in pixels
type Plate = tuple[int, int, int, int]

# Each channel of a color goes up to 255. The first is for what was rounded. The second is how far
# away everything else has to be from the color of a team.
SAME, OTHER = 3, 40
# Pixels around the point that is looked at
AROUND = 4
# How far to look for the line around a thing, and how many pixels of one color are more than the
# mix of two colors at an edge
FARTHEST_LINE = 400
# The thinnest line around a figure, in centimeters, as in BattleScene.cpp. Far away it gets so thin
# that all of its pixels are mixed with others. This is how many it needs to be found for sure.
THINNEST_LINE, WIDE_ENOUGH = 6, 3
# How far above and below the middle of a figure to look for its lines too, in pixels
OTHER_ROWS = (0, -15, 15, -30, 30)
# How far below the middle of an alien its head is never in the way, in centimeters
BELOW_THE_HEAD = 45
# Whoever is nearer than this to the left or right side of the window can be cut off.
NEAR_THE_EDGE = 60
WIDER_THAN_AN_EDGE = 2
DARK_LINE = 0.01
# In centimeters: from the middle of a tile to the middle of the strip of its frame, and how far
# away from the camera a strip is still some pixels wide
TO_THE_STRIP = 79.5
NEAR_ENOUGH = 3000
# In centimeters from somebody's feet: a point between them and the ring, and the middle of its
# strip
INSIDE_THE_RING, ON_THE_RING = 49, 61.5
ENOUGH_OF_THE_RING = 5

# The least contrast in all pictures: what WCAG calls AAA for whoever fights and for texts, and what
# it asks of everything that is no text. The first is 7 in all rows of docs/colors.md too. What is
# out of view matters less, but one still has to see the walls there.
FIGURES, THINGS, OUT_OF_VIEW, TEXTS = 7.0, 3.0, 2.0, 7.0


class Contrasts(NamedTuple):
    """The worst that a picture has, each with what it is between."""

    figures: tuple[float, str]
    things: tuple[float, str]
    out_of_view: tuple[float, str]
    texts: tuple[float, str]


class Moment(NamedTuple):
    name: str
    battle_id: str
    known: int
    scene: Thing
    # Who is in the middle, which can be the marker of somebody
    unit: Thing
    view: View
    # When not all orders are played, how many are, and where the chosen soldier can walk to
    orders: int | None = None
    steps: tuple[Thing, ...] = ()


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


def is_marker(unit: Thing) -> bool:
    return "hp" not in unit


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
    is_there = unit["at"][2] == 0 and unit["height"] > 0 and not is_marker(unit)
    return is_there * (unit["height"] + enemies(unit, scene, 9))


def in_a_fight(unit: Thing, scene: Thing) -> float:
    if unit["team"] != TEAM or not enemies(unit, scene, 6):
        return 0
    return enemies(unit, scene, 6) + near(unit, scene, set(), 1.5) / 10


def was_seen(unit: Thing, scene: Thing) -> float:
    return is_marker(unit) * (1 + near(unit, scene, set(), 3))


# Each says how good a moment is for its picture, or 0 when it is none.
SCORES: dict[str, Callable[[Thing, Thing], float]] = {
    "bushes": beside_bushes,
    "upstairs": upstairs,
    "inside": inside,
    "hill": on_a_hill,
    "fight": in_a_fight,
    "marker": was_seen,
}


def belly_of(unit: Thing) -> Point:
    x, y, z = middle_of(unit["at"], unit["height"])
    return x, y, z + BELLY


type Best = tuple[float, str, int, Thing, Thing]


def find_best(library: Outside, loads: list[Thing]) -> dict[str, list[Best]]:
    """Look for good moments for each picture in some finished battles. The best one comes first."""
    found: dict[str, list[Best]] = {}
    for load in loads:
        battle_id = library.answer("load", **load)["battle_id"]
        about = {"battle_id": battle_id, "team": TEAM}
        last = library.answer("update", **about, known=0)["known"]
        # Moments right after each other look nearly the same.
        for known in range(1, last + 1, 5):
            scene = library.answer("scene", **about, known=known)["scene"]
            for unit in [*scene["units"], *scene["markers"]]:
                for name, score_of in SCORES.items():
                    score = 0 if unit.get("is_dead") else score_of(unit, scene)
                    if score > 0:
                        found.setdefault(name, []).append((score, battle_id, known, scene, unit))
    for moments in found.values():
        moments.sort(key=lambda moment: moment[0], reverse=True)
    return found


def find_moments(library: Outside, large: list[Thing], small: list[Thing]) -> Iterator[Moment]:
    """Find a moment for each picture, in a large battle if there is one, and in a small one if not.

    `large` and `small` have the request that loads each battle.
    """
    best = find_best(library, small) | find_best(library, large)
    choose = Random(1)  # noqa: S311  Always the same choices
    for name in SCORES:
        if name not in best:
            raise ScreenError(f"no battle has a moment for the picture {name!r}")
        for _, battle_id, known, scene, unit in best[name]:
            others = [
                box
                for on, box in solid_boxes(scene, unit["at"][2])
                if on != {"unit": unit.get("id")}
            ]
            # Somebody can stand where nobody sees them from any side.
            if view := clear_view(belly_of(unit), others, choose, (1500, 1900)):
                yield Moment(name, battle_id, known, scene, unit, view)
                break
        else:
            raise ScreenError(f"nobody can see the middle of the picture {name!r}")


def find_somebody_who_aims(library: Outside, loads: list[Thing]) -> Moment:
    """Look for a soldier who can walk and shoot, with an enemy in the middle of the picture."""
    best: tuple[int, Thing, int, Thing, Thing] | None = None
    for load in loads:
        orders = library.answer("check", battle_id=load["battle_id"])["orders"]
        for played in range(0, orders, 3):
            library.answer("load", **load, orders=played)
            about = {"battle_id": load["battle_id"], "team": TEAM}
            update = library.answer("update", **about, known=0)
            # The game chooses the first one.
            can = min(update["choices"], key=lambda each: each["unit"], default=None)
            if can and can["steps"] and len(can["shots"]) > (best[0] if best else 0):
                scene = library.answer("scene", **about, known=update["known"])["scene"]
                best = len(can["shots"]), load, played, scene | {"known": update["known"]}, can
    if best is None:
        raise ScreenError("nobody in any battle can walk and shoot")
    _, load, played, scene, can = best
    units = {unit["id"]: unit for unit in scene["units"]}
    shooter, target = units[can["unit"]], units[can["shots"][0]["target"]]
    choose = Random(1)  # noqa: S311  Always the same choices
    floor = shooter["at"][2]
    others = [box for on, box in solid_boxes(scene, floor) if on != {"unit": target["id"]}]
    walk = [list(step["to"]) for step in can["steps"]]
    tiles = tuple(tile for tile in scene["tiles"] if tile["at"] in walk)
    for _ in range(50):
        view = clear_view(belly_of(target), others, choose, (1500, 2300))
        if view and view.on_screen(belly_of(shooter), (1280, 720)):
            known = scene["known"]
            return Moment("aim", load["battle_id"], known, scene, shooter, view, played, tiles)
    raise ScreenError("nobody can see both who shoots and at whom")


def steps_for(moment: Moment, begin: Thing, file: Path) -> list[Thing]:
    """Return what the game has to do for a picture."""
    level = moment.unit["at"][2]
    highest = max(tile["at"][2] for tile in moment.scene["tiles"])
    floors = [{"key": "PageDown"}] * highest + [{"key": "PageUp"}] * level
    begin = begin if moment.orders is None else {"load": begin["load"] | {"orders": moment.orders}}
    show = [{"begin": begin}, {"show_at": moment.known}, {"look": moment.view.as_step()}]
    return [*show, *floors, {"picture": file.as_posix()}]


class Seen(NamedTuple):
    """Something that has to be in a picture when nothing is in front of it."""

    on: Thing
    name: str
    at: Point
    # Of a unit or a marker
    team: str | None = None
    in_view: bool = True


def everything_to_see(scene: Thing, highest: int) -> Iterator[Seen]:
    for unit in scene["units"]:
        if not unit["is_dead"]:
            # From above, the head of an alien with its lines is in front of the middle of its body.
            x, y, z = belly_of(unit)
            at = (x, y, z) if unit["team"] == TEAM else (x, y, z - BELOW_THE_HEAD)
            yield Seen({"unit": unit["id"]}, unit["name"], at, unit["team"])
    for marker in scene["markers"]:
        yield Seen({"marker": marker["unit"]}, "a marker", belly_of(marker), marker["team"])
    for obstacle in scene["obstacles"]:
        if level_of("obstacles", obstacle) <= highest:
            for at in obstacle["tiles"]:
                top = max(obstacle["top"], obstacle["foot"] + 1)
                middle = middle_of(at, (obstacle["foot"] + top) / 2)
                on = {"obstacle": obstacle["id"]}
                yield Seen(on, obstacle["kind"], middle, in_view=obstacle["in_view"])
    for tile in scene["tiles"]:
        if tile["at"][2] <= highest:
            middle = middle_of(tile["at"], tile["height"] + tile["rise"] / 2)
            yield Seen({"tile": tile["at"]}, tile["terrain"], middle, in_view=tile["in_view"])


def covers(scene: Thing, highest: int) -> Iterator[tuple[Thing, tuple[Point, Point]]]:
    """Return a box around everything that could be in front of something else."""
    yield from solid_boxes(scene, highest)
    # A click goes through these, and a look does not.
    for marker in scene["markers"]:
        x, y, z = middle_of(marker["at"], marker["height"])
        yield {"marker": marker["unit"]}, ((x - 70, y - 70, z), (x + 70, y + 70, z + 200))
    for unit in scene["units"]:
        x, y, z = middle_of(unit["at"], unit["height"])
        if unit["is_dead"]:
            yield {}, ((x - 80, y - 80, z), (x + 80, y + 80, z + 30))
        else:
            # The bars that show their cover
            yield {"unit": unit["id"]}, ((x - 100, y - 100, z - 30), (x + 100, y + 100, z + 90))
    for link in scene["links"]:
        ends = [middle_of(link[end]["at"], link[end]["height"]) for end in ("a", "b")]
        (west, east), (north, south), (foot, top) = (
            sorted(each) for each in zip(*ends, strict=True)
        )
        wide = TILE / 2
        yield {}, ((west - wide, north - wide, foot), (east + wide, south + wide, top))


def difference(one: Color, other: Color) -> int:
    return max(abs(here - there) for here, there in zip(one, other, strict=True))


def is_like(one: Color, other: Color) -> bool:
    return difference(one, other) <= SAME


def pixels(part: Image.Image) -> Counter[Color]:
    """Count how often each color is in a picture."""
    return Counter(zip(*[iter(part.tobytes())] * 3, strict=True))


def pixel_at(picture: Image.Image, across: int, down: int) -> Color:
    red, green, blue = picture.crop((across, down, across + 1, down + 1)).tobytes()
    return red, green, blue


def color_at(picture: Image.Image, x: float, y: float, *, is_figure: bool) -> Color:
    """Return the most common color around a pixel.

    Of a thing or a tile, that is the color of a face, even if the pixel is right on one of the dark
    lines between them. A marker is dark itself.
    """
    across, down = round(x), round(y)
    part = picture.crop((across - AROUND, down - AROUND, across + AROUND + 1, down + AROUND + 1))
    colors = pixels(part).most_common()
    return next(
        (color for color, _ in colors if is_figure or luminance(color) > DARK_LINE), colors[0][0]
    )


def colors_beside(picture: Image.Image, x: float, y: float, step: int) -> Iterator[Color]:
    """Return one color after the other on the way to the left or right, without mixed ones."""
    row = round(y)
    last, wide = (0, 0, 0), 0
    for number in range(FARTHEST_LINE):
        across = round(x) + step * number
        if not 0 <= across < picture.width:
            return
        here = pixel_at(picture, across, row)
        wide = wide + 1 if difference(here, last) <= SAME else 1
        last = here
        if wide == WIDER_THAN_AN_EDGE:
            yield here


def lines_around(
    picture: Image.Image, seen: Seen, at: tuple[float, float], color: Color
) -> list[Color]:
    """Return the colors of the lines around a thing, or nothing when nobody can see them."""
    x, y = at
    # Between the head and the body of a figure, the lines of both cross. So a thing has only one
    # row in which to look, and a figure has some more.
    for row, step in product(OTHER_ROWS if seen.team else (0,), (-1, 1)):
        if not 0 <= y + row < picture.height:
            continue
        beside = colors_beside(picture, x, y + row, step)
        if not seen.team:
            if line := next((each for each in beside if luminance(each) <= DARK_LINE), None):
                return [line]
            continue
        wanted = lines_of(seen.team, is_marker="marker" in seen.on)
        # First comes the thing itself.
        inside = next(beside, color)
        outside = dropwhile(partial(is_like, inside), beside)
        there = list(islice(outside, len(wanted)))
        if len(there) == len(wanted) and all(
            difference(each, color_of(line)) <= SAME
            for each, line in zip(there, wanted, strict=True)
        ):
            return there
    return []


def check_colors(seen: Seen, color: Color, where: str) -> None:
    """Check that everybody has the color of their team, and nothing else looks like that."""
    if "marker" in seen.on:
        # The color of its team is a line around it.
        return
    for team, wanted in TEAM_COLORS.items():
        distance = difference(color, color_of(wanted))
        if team == seen.team:
            expect(distance <= SAME, f"{where}, and {color} is not the color of the {team}")
        else:
            expect(distance >= OTHER, f"{where}, and {color} looks like one of the {team}")


def check_texts(picture: Image.Image, plates: list[Plate]) -> tuple[float, str]:
    """Return the worst contrast of a text with its plate."""
    worst = (HIGHEST_CONTRAST, "no text")
    for number, plate in enumerate(plates):
        left, top, right, bottom = plate
        is_inside = left >= 0 and top >= 0 and right <= picture.width and bottom <= picture.height
        expect(is_inside, f"the text at {plate} is not inside of the window")
        for other in plates[:number]:
            is_apart = (
                right <= other[0] or left >= other[2] or bottom <= other[1] or top >= other[3]
            )
            expect(is_apart, f"the texts at {plate} and {other} lie on each other")
        # Without its edges, where the plate mixes with what is behind it
        part = picture.crop((left + 2, top + 2, right - 2, bottom - 2))
        counts = pixels(part)
        [(common, _)] = counts.most_common(1)
        # A single pixel says nothing.
        brightest = max((color for color, count in counts.items() if count > 1), key=luminance)
        worst = min(worst, (contrast(common, brightest), f"the text at {plate} and its plate"))
    return worst


def check_inside_the_ring(
    picture: Image.Image,
    moment: Moment,
    boxes: list[tuple[Thing, tuple[Point, Point]]],
    grounds: dict[tuple[str, bool], Color],
) -> None:
    """Check that one sees the tile between the feet of who is chosen and the ring around them."""
    unit = moment.unit
    x, y, z = middle_of(unit["at"], unit["height"])
    tile = next(tile for tile in moment.scene["tiles"] if tile["at"] == unit["at"])
    camera, found = moment.view.camera(), 0
    for turn in range(0, 360, 10):
        across, down = cos(radians(turn)), sin(radians(turn))
        # On the side of the camera, because the body hides the other one
        if across * (camera[0] - x) + down * (camera[1] - y) < 0:
            continue
        inside, on_it = (
            moment.view.on_screen((x + across * far, y + down * far, z + 3), picture.size)
            for far in (INSIDE_THE_RING, ON_THE_RING)
        )
        around_it = (
            box for on, box in boxes if on not in ({"tile": unit["at"]}, {"unit": unit["id"]})
        )
        if (
            inside
            and on_it
            and not any(is_in_the_way(box, camera, (x, y, z + 3)) for box in around_it)
        ):
            ground, ring = (pixel_at(picture, *map(round, at)) for at in (inside, on_it))
            is_there = difference(ground, grounds[tile["terrain"], tile["in_view"]]) <= SAME
            found += is_there and difference(ring, color_of(WHITE)) <= SAME
    expect(found >= ENOUGH_OF_THE_RING, f"only {found} points have the ring, and the tile in it")


def check_frames(
    picture: Image.Image,
    moment: Moment,
    boxes: list[tuple[Thing, tuple[Point, Point]]],
    plates: list[Plate],
    grounds: dict[tuple[str, bool], Color],
) -> tuple[float, str]:
    """Return the worst contrast between a tile and the frame that says that one can walk there."""
    wanted, camera = color_of(TEAM_COLORS[TEAM]), moment.view.camera()
    worst, found = (HIGHEST_CONTRAST, "no frame"), 0
    for tile in moment.steps:
        x, y, z = middle_of(tile["at"], tile["height"])
        strip = (x + TO_THE_STRIP, y, z + 2)
        at = moment.view.on_screen(strip, picture.size)
        is_hidden = tile["at"][2] > moment.unit["at"][2]
        if is_hidden or tile["rise"] or not at or dist(camera, strip) > NEAR_ENOUGH:
            continue
        if any(is_on(at, plate) for plate in plates) or any(
            is_in_the_way(box, camera, strip) for on, box in boxes if on != {"tile": tile["at"]}
        ):
            continue
        across, down = round(at[0]), round(at[1])
        beside = (across - AROUND, down - AROUND, across + AROUND + 1, down + AROUND + 1)
        colors = pixels(picture.crop(beside))
        is_there = any(difference(color, wanted) <= SAME for color in colors)
        expect(is_there, f"the frame on {tile['at']} at {across}, {down} is not to be seen")
        found += 1
        if ground := grounds.get((tile["terrain"], tile["in_view"])):
            worst = min(worst, (contrast(wanted, ground), f"a frame and {tile['terrain']}"))
    expect(found > 0, "there is no frame on a tile to walk to")
    return worst


def check_picture(
    file: Path, moment: Moment, plates: list[Plate], size: tuple[int, int]
) -> Contrasts:
    """Check everything that a picture has to show, and return the worst contrasts in it."""
    with Image.open(file) as opened:
        picture = opened.convert("RGB")
    expect(picture.size == size, f"{file} is {picture.size} large, and not {size}")
    highest = moment.unit["at"][2]
    boxes = list(covers(moment.scene, highest))
    camera = moment.view.camera()
    # By their names, and whether they are in view
    grounds: dict[tuple[str, bool], Color] = {}
    # What stands there, its brightest and its darkest color
    standing: list[tuple[Seen, str, Color, Color]] = []
    for seen in everything_to_see(moment.scene, highest):
        at = moment.view.on_screen(seen.at, picture.size)
        if not at or any(is_on(at, plate) for plate in plates):
            continue
        if any(is_in_the_way(box, camera, seen.at) for other, box in boxes if other != seen.on):
            continue
        color = color_at(picture, *at, is_figure=bool(seen.team))
        if "tile" in seen.on:
            grounds[seen.name, seen.in_view] = color
            continue
        name = f"{seen.name} at {at[0]:.0f}, {at[1]:.0f}"
        check_colors(seen, color, f"{file} shows {name}")
        lines = lines_around(picture, seen, at, color)
        is_near_the_edge = min(at[0], picture.width - at[0]) < NEAR_THE_EDGE
        width = THINNEST_LINE * moment.view.pixels_per_centimeter(seen.at, picture.width)
        can_be_missing = is_near_the_edge or width < WIDE_ENOUGH
        expect(bool(lines) or can_be_missing, f"{file} shows {name} without the lines around it")
        if lines:
            # An alien stands out because of its white line, and not because of its red.
            is_red = seen.team not in (None, TEAM)
            shades = lines if is_red else [color, *lines]
            bright, dark = max(shades, key=luminance), min(shades, key=luminance)
            standing.append((seen, name, bright, dark))
    worst: dict[str, tuple[float, str]] = {
        "figures": (HIGHEST_CONTRAST, "nobody"),
        "things": (HIGHEST_CONTRAST, "nothing"),
        "out_of_view": (HIGHEST_CONTRAST, "nothing"),
    }
    for seen, name, bright, dark in standing:
        limit = "figures" if seen.team else "things" if seen.in_view else "out_of_view"
        found = [(contrast(bright, dark), f"{name} and its line")]
        for (ground, in_view), there in grounds.items():
            # All tiles beside a thing out of view are out of view too.
            if seen.in_view or not in_view:
                where = f"{ground} {'in view' if in_view else 'out of view'}"
                best = max(contrast(bright, there), contrast(dark, there))
                found.append((best, f"{name} and {where}"))
        worst[limit] = min(worst[limit], *found)
    if moment.steps:
        check_inside_the_ring(picture, moment, boxes, grounds)
        frames = check_frames(picture, moment, boxes, plates, grounds)
        worst["figures"] = min(worst["figures"], frames)
    expect(any(seen.team for seen, *_ in standing), f"{file} does not show anybody")
    expect(not all(seen.team for seen, *_ in standing), f"{file} does not show any things")
    all_of_them = [*worst.values(), check_texts(picture, plates)]
    return Contrasts(*((least, f"{what}, in {file.name}") for least, what in all_of_them))


def is_on(at: tuple[float, float], plate: Plate) -> bool:
    return plate[0] - AROUND <= at[0] <= plate[2] + AROUND and (
        plate[1] - AROUND <= at[1] <= plate[3] + AROUND
    )
