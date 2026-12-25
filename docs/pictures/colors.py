# /// script
# requires-python = ">=3.14"
# dependencies = ["numpy", "pillow"]
# ///
"""Work out the free colors of the 3D graphics, and draw them on every kind of ground.

`uv run --script docs/pictures/colors.py` prints the table for docs/colors.md, and writes colors.png
beside this file. docs/colors.md says what all of this is for. It needs the font Inter, which
`apt install fonts-inter` puts where this looks for it. Name another folder if it is not there.

A color is worked out in OKLab, where the distance between two colors is about how different they
look to people. The four matrices after it show the same color to people who see colors differently
(Machado, Oliveira and Fernandes, 2009).
"""

import sys
from itertools import product
from pathlib import Path
from typing import NamedTuple

import numpy as np
from numpy.typing import NDArray
from PIL import Image, ImageDraw, ImageFont

type Color = NDArray[np.float64]
# Strength, hue in degrees, and luminance, which is what WCAG measures contrast with
type Tone = tuple[float, float, float]

TO_CONES = np.array(
    [
        [0.4122214708, 0.5363325363, 0.0514459929],
        [0.2119034982, 0.6806995451, 0.1073969566],
        [0.0883024619, 0.2817188376, 0.6299787005],
    ]
)
TO_LAB = np.array(
    [
        [0.2104542553, 0.7936177850, -0.0040720468],
        [1.9779984951, -2.4285922050, 0.4505937099],
        [0.0259040371, 0.7827717662, -0.8086757660],
    ]
)
LUMINANCE = np.array([0.2126, 0.7152, 0.0722])
KINDS_OF_SIGHT = np.array(
    [
        np.eye(3),
        [
            [0.152286, 1.052583, -0.204868],
            [0.114503, 0.786281, 0.099216],
            [-0.003882, -0.048116, 1.051998],
        ],
        [
            [0.367322, 0.860646, -0.227968],
            [0.280085, 0.672501, 0.047413],
            [-0.011820, 0.042940, 0.968881],
        ],
        [
            [1.255528, -0.076749, -0.178779],
            [-0.078411, 0.930809, 0.147602],
            [0.004733, 0.691367, 0.303900],
        ],
    ]
)


class Range(NamedTuple):
    """What people still take for this ground or thing: from the lowest to the highest value."""

    strength: tuple[float, float]
    hue: tuple[float, float]
    luminance: tuple[float, float]


# No luminance between DARKEST_BRIGHT and BRIGHTEST_DARK, because nothing stands out on that.
BRIGHTEST_DARK, DARKEST_BRIGHT = 0.045, 0.325
# Darker than this is only what a team does not see.
DARKEST = 0.024
GRAY = (0.0, 0.012)
GROUND = {
    "grass": Range((0.08, 0.12), (135, 150), (0.030, BRIGHTEST_DARK)),
    "crops": Range((0.06, 0.10), (95, 118), (0.030, BRIGHTEST_DARK)),
    "water": Range((0.10, 0.17), (240, 265), (DARKEST, BRIGHTEST_DARK)),
    "street": Range(GRAY, (240, 270), (DARKEST, 0.028)),
    "pavement": Range(GRAY, (240, 270), (0.036, BRIGHTEST_DARK)),
    "dirt": Range((0.04, 0.07), (45, 70), (DARKEST, 0.034)),
    "floor": Range((0.04, 0.08), (60, 90), (0.034, BRIGHTEST_DARK)),
    "roof": Range((0.04, 0.10), (300, 385), (DARKEST, BRIGHTEST_DARK)),
    "sand": Range((0.07, 0.11), (80, 95), (DARKEST_BRIGHT, 0.50)),
    "snow": Range((0.0, 0.02), (220, 260), (0.45, 0.62)),
}
THINGS = {
    "wall": Range((0.01, 0.03), (75, 95), (0.36, 0.55)),
    "stone": Range(GRAY, (240, 260), (DARKEST_BRIGHT, 0.38)),
    "metal": Range((0.03, 0.06), (225, 250), (DARKEST_BRIGHT, 0.45)),
    "wood": Range((0.07, 0.11), (55, 75), (DARKEST_BRIGHT, 0.40)),
    "door": Range((0.10, 0.17), (45, 62), (DARKEST_BRIGHT, 0.42)),
    "glass": Range((0.06, 0.12), (190, 215), (0.45, 0.65)),
    "bush or tree": Range((0.12, 0.20), (135, 150), (DARKEST_BRIGHT, 0.50)),
}
SIGNS: dict[str, Tone] = {
    "soldier": (0.10, 245, 0.63),
    "alien": (0.30, 27, 0.225),
    "warning": (0.17, 90, 0.66),
    "text": (0.0, 0, 0.95),
}
INK = "#080a0e"
FONTS = Path(sys.argv[1] if len(sys.argv) > 1 else "/usr/share/fonts/opentype/inter")
MOST_FREE = 6
# From this luminance on, a color has 7 to 1 on every dark ground.
DIMMEST = 0.62
BRIGHTEST_DARK_GROUND = 0.1
# A thing in the way is told apart by its shape too, so the distance to it counts for more.
THING_WEIGHT = 1.6


def seen(color: Color) -> Color:
    """Return the place of a color in OKLab, once for each kind of sight."""
    cones = np.clip(KINDS_OF_SIGHT @ color, 0, 1) @ TO_CONES.T
    return np.cbrt(cones) @ TO_LAB.T


def color_of(tone: Tone) -> Color:
    """Return the color with this hue and luminance, as strong as a screen can show it."""
    strength, hue, luminance = tone
    around = np.radians(hue)
    while strength > 0:
        low, high = 0.0, 1.0
        color = np.zeros(3)
        for _ in range(24):
            middle = (low + high) / 2
            lab = np.array([middle, strength * np.cos(around), strength * np.sin(around)])
            color = np.linalg.solve(TO_CONES, np.linalg.solve(TO_LAB, lab) ** 3)
            if LUMINANCE @ np.clip(color, 0, None) < luminance:
                low = middle
            else:
                high = middle
        if color.min() > -0.002 and color.max() < 1.002:
            return np.clip(color, 0, 1)
        strength -= 0.01
    return np.full(3, luminance)


def written(color: Color) -> str:
    screen = np.where(color <= 0.0031308, 12.92 * color, 1.055 * color ** (1 / 2.4) - 0.055)
    return "#" + "".join(f"{round(float(each) * 255):02x}" for each in screen)


def in_numbers(color: str) -> bytes:
    """Return red, green and blue from 0 to 255, which people read more easily."""
    return bytes.fromhex(color.removeprefix("#"))


def contrast(one: float, other: float) -> float:
    return (max(one, other) + 0.05) / (min(one, other) + 0.05)


def distances(some: Color, others: Color) -> Color:
    """Return how different each looks from each, for whoever tells the two apart worst."""
    apart = np.linalg.norm(some[:, None] - others[None], axis=-1)
    return apart.min(axis=-1)


def spread(count: int, between: Color, to_pinned: Color) -> tuple[float, list[int]]:
    """Choose candidates so that the smallest distance between any two is as large as possible.

    Start with each candidate once, and always add the one that is farthest from all others. Then
    replace one at a time for as long as that helps.
    """
    best = (-1.0, list[int]())
    for first in range(len(to_pinned)):
        chosen = [first]
        while len(chosen) < count:
            chosen.append(int(np.minimum(between[:, chosen].min(axis=1), to_pinned).argmax()))
        score = -1.0
        while True:
            for place in range(count):
                others = chosen[:place] + chosen[place + 1 :]
                free = np.minimum(between[:, others].min(axis=1, initial=9), to_pinned)
                chosen[place] = int(free.argmax())
            pairs = between[np.ix_(chosen, chosen)] + 9 * np.eye(count)
            now = float(min(pairs.min(), to_pinned[chosen].min()))
            if now <= score:
                break
            score = now
        best = max(best, (score, sorted(chosen)))
    return best


def push_apart(ranges: dict[str, Range], fixed: list[Color]) -> dict[str, Color]:
    """Let all colors push each other away, like magnets with the same pole, until they are at rest.

    None may leave its range. The push grows quickly when two get close, so the closest pairs count
    most. Each color in turn goes to where the push is weakest, until none wants to move any more.
    """
    choices = {
        name: [color_of(tone) for tone in product(*(np.linspace(*part, 5) for part in each))]
        for name, each in ranges.items()
    }
    places = {name: np.array([seen(each) for each in some]) for name, some in choices.items()}
    at = dict.fromkeys(ranges, 62)
    signs = np.array([seen(each) for each in fixed])
    moved = True
    while moved:
        moved = False
        for name, here in places.items():
            others = [places[other][at[other]] for other in ranges if other != name]
            apart = distances(here, np.concatenate([np.array(others), signs]))
            push = (1 / apart**4).sum(axis=1)
            best = int(push.argmin())
            if push[best] < push[at[name]] * 0.999:
                at[name], moved = best, True
    return {name: choices[name][at[name]] for name in ranges}


def write_numbers(
    pen: ImageDraw.ImageDraw, right: int, y: int, color: str, font: ImageFont.FreeTypeFont
) -> None:
    """Write red, green and blue in a column each, with the ones below the ones.

    Every digit gets the same room, because a 1 is narrower than an 8 in most fonts.
    """
    digit, column = 18, 72
    for place, number in enumerate(reversed(in_numbers(color))):
        for power, sign in enumerate(reversed(str(number))):
            x = right - place * column - power * digit
            pen.text((x, y), sign, fill="white", font=font, anchor="mm")


def draw(pinned: dict[str, Color], figures: dict[str, str]) -> None:
    """Draw every figure on every pinned color, in the shape that it has in a battle."""
    wide, high, left = 270, 160, 330
    regular = ImageFont.truetype(FONTS / "Inter-Medium.otf", 28)
    bold = ImageFont.truetype(FONTS / "Inter-SemiBold.otf", 30)
    shapes = ["alien", "tile to walk to", "soldier", "warning", "text"]
    picture = Image.new("RGB", (left + wide * len(shapes), high * (len(pinned) + 1)), INK)
    pen = ImageDraw.Draw(picture)
    for column, shape in enumerate(shapes):
        x, color = left + column * wide + wide // 2, figures.get(shape, figures["soldier"])
        pen.text((x, high // 2 - 40), shape.capitalize(), fill="white", font=bold, anchor="mm")
        pen.text((x, high // 2), color, fill="white", font=regular, anchor="mm")
        write_numbers(pen, x + 90, high // 2 + 40, color, regular)
    for row, (name, ground) in enumerate(pinned.items(), start=1):
        top, y = row * high, row * high + high // 2
        pen.rectangle([left, top, picture.width, top + high], fill=written(ground))
        pen.text((28, y - 40), name.capitalize(), fill="white", font=bold, anchor="lm")
        pen.text((28, y), written(ground), fill="white", font=regular, anchor="lm")
        write_numbers(pen, 216, y + 40, written(ground), regular)
        middles = [left + column * wide + wide // 2 for column in range(len(shapes))]
        alien, tile, soldier, warning, text = middles

        for size, color in [(62, INK), (52, figures["text"]), (40, figures["alien"])]:
            top_of_it, foot = y + 10 - 1.15 * size, y + 10 + 0.62 * size
            pen.polygon(
                [(alien, top_of_it), (alien + size, foot), (alien - size, foot)], fill=color
            )

        frame = [tile - 60, y - 54, tile + 60, y + 54]
        pen.rectangle(frame, outline=INK, width=22)
        inner = [frame[0] + 6, frame[1] + 6, frame[2] - 6, frame[3] - 6]
        pen.rectangle(inner, outline=figures["soldier"], width=10)

        body = [soldier - 34, y - 48, soldier + 34, y + 48]
        pen.rectangle(body, fill=figures["soldier"], outline=INK, width=10)

        pen.rectangle([warning - 84, y - 28, warning + 84, y + 28], fill=INK)
        for start in range(warning - 78, warning + 60, 36):
            stripe = [
                (start, y + 22),
                (start + 18, y + 22),
                (start + 32, y - 22),
                (start + 14, y - 22),
            ]
            pen.polygon(stripe, fill=figures["warning"])

        pen.rounded_rectangle([text - 98, y - 30, text + 98, y + 30], 8, fill=INK)
        pen.text((text, y), "65% to hit", fill=figures["text"], font=bold, anchor="mm")
    picture.save(Path(__file__).with_suffix(".png"), optimize=True)


def main() -> None:
    signs = {name: color_of(tone) for name, tone in SIGNS.items()}
    pinned = push_apart(GROUND | THINGS, list(signs.values()))
    bright = [each for each in pinned.values() if LUMINANCE @ each > BRIGHTEST_DARK_GROUND]
    candidates = {
        written(color): color
        for hue in range(0, 360, 5)
        for luminance in (DIMMEST, 0.68, 0.74, 0.80, 0.86)
        for strength in (0.08, 0.14, 0.20, 0.26)
        for color in [color_of((strength, hue, luminance))]
    }
    places = np.array([seen(each) for each in candidates.values()])
    to_signs = distances(places, np.array([seen(each) for each in signs.values()])).min(axis=1)
    to_things = distances(places, np.array([seen(each) for each in bright])).min(axis=1)
    to_pinned = np.minimum(to_signs, THING_WEIGHT * to_things)
    between = distances(places, places)

    ink = LUMINANCE @ color_of((0.0, 0, 0.003))
    names = list(candidates)
    print("| Free colors | Take these | Smallest distance |\n| --- | --- | --- |")
    for count in range(1, MOST_FREE + 1):
        score, chosen = spread(count, between, to_pinned)
        colors = [names[each] for each in chosen]
        take = ", ".join(f"`{each}`" for each in colors)
        print(f"| {count} | {take} | {score:.3f} |")
    print(
        "\n| Pinned | Color | Red | Green | Blue | Luminance | Weakest figure on it |\n"
        "| --- | --- | ---: | ---: | ---: | ---: | ---: |"
    )
    for name, color in (pinned | signs).items():
        light = float(LUMINANCE @ color)
        weakest = min(
            max(contrast(float(LUMINANCE @ each), light), contrast(light, float(ink)))
            for name_of_sign, each in signs.items()
            # A red this strong cannot be bright. A line in the color of the text does that for it.
            if name_of_sign != "alien"
        )
        on_it = "" if name in signs else f"{weakest:.1f} to 1"
        code = written(color)
        parts = " | ".join(map(str, in_numbers(code)))
        print(f"| {name.capitalize()} | `{code}` | {parts} | {light:.3f} | {on_it} |")
    draw(pinned, {name: written(color) for name, color in signs.items()})


if __name__ == "__main__":
    main()
