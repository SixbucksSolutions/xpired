# /// script
# requires-python = ">=3.15"
# dependencies = ["fonttools", "uharfbuzz"]
# ///
"""Draws the pictures in architecture.md, each for a light and a dark page.

`uv run --script docs/pictures/pictures.py` writes them beside this file. It needs the font Inter,
which `apt install fonts-inter` puts where this looks for it. Name another folder if it
is not there.

All letters become outlines, so that a picture looks the same on a computer without that font.
"""

import sys
from collections.abc import Callable, Iterable
from html import escape
from pathlib import Path
from typing import NamedTuple

import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

FONTS = Path(sys.argv[1] if len(sys.argv) > 1 else "/usr/share/fonts/opentype/inter")
WIDTH = 860


class Theme(NamedTuple):
    ink: str
    soft: str
    line: str
    box: str
    accent_line: str
    accent: str


THEMES = {
    "light": Theme("#1f2328", "#59636e", "#818b98", "#f6f8fa", "#0969da", "#ddf4ff"),
    "dark": Theme("#f0f6fc", "#b1bac4", "#7d8590", "#151b23", "#4493f8", "#10274a"),
}


class Font:
    def __init__(self, name: str) -> None:
        path = FONTS / name
        self._glyphs = TTFont(path)
        self._outlines = self._glyphs.getGlyphSet()
        self._shaper = hb.Font(hb.Face(hb.Blob.from_file_path(str(path))))
        self._units: int = self._glyphs["head"].unitsPerEm

    def outline(self, words: str, x: float, y: float, size: float, anchor: str) -> str:
        """Return the outline of a line of text that stands on y.

        It takes two steps. HarfBuzz, the library `uharfbuzz`, chooses a shape for each letter and
        says how far the next one is away, which depends on both: "AV" is closer together than "AH".
        fontTools then draws each shape as lines and curves, in the language of an SVG `path`.

        A font has a grid of its own, with `_units` to the size of a letter, and its y grows upward.
        In an SVG it grows downward, so `place` makes the shapes smaller, turns them over and moves
        them.
        """
        buffer = hb.Buffer()
        buffer.add_str(words)
        buffer.guess_segment_properties()
        hb.shape(self._shaper, buffer)
        scale = size / self._units
        width = sum(at.x_advance for at in buffer.glyph_positions) * scale
        left = x - {"left": 0, "middle": width / 2, "right": width}[anchor]
        pen = SVGPathPen(self._outlines, ntos=lambda number: f"{number:.1f}".removesuffix(".0"))
        for info, at in zip(buffer.glyph_infos, buffer.glyph_positions, strict=True):
            place = (scale, 0, 0, -scale, left + at.x_offset * scale, y - at.y_offset * scale)
            glyph = self._glyphs.getGlyphName(info.codepoint)
            self._outlines[glyph].draw(TransformPen(pen, place))
            left += at.x_advance * scale
        return pen.getCommands()


REGULAR, BOLD = Font("Inter-Regular.otf"), Font("Inter-SemiBold.otf")


class Picture:
    def __init__(self, theme: Theme) -> None:
        self.theme = theme
        self._parts: list[str] = []

    def words(
        self, x: float, y: float, words: str, *, size: float = 14, anchor: str = "middle"
    ) -> None:
        self._parts.append(
            f'<path fill="{self.theme.ink}" d="{REGULAR.outline(words, x, y, size, anchor)}"/>'
        )

    def title(self, x: float, y: float, words: str, anchor: str = "middle") -> None:
        self._parts.append(
            f'<path fill="{self.theme.ink}" d="{BOLD.outline(words, x, y, 17, anchor)}"/>'
        )

    def frame(self, x: float, y: float, w: float, h: float, *, accent: bool = False) -> None:
        theme = self.theme
        fill, line = (theme.accent, theme.accent_line) if accent else (theme.box, theme.line)
        self._parts.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{fill}" stroke="{line}"'
            ' stroke-width="1.5"/>'
        )

    def box(
        self,
        place: tuple[float, float, float, float],
        title: str,
        lines: Iterable[str] = (),
        *,
        accent: bool = False,
    ) -> None:
        x, y, w, h = place
        self.frame(x, y, w, h, accent=accent)
        lines = tuple(lines)
        first = y + h / 2 - len(lines) * 10.5 + 6
        self.title(x + w / 2, first, title)
        for number, line in enumerate(lines, start=1):
            outline = REGULAR.outline(line, x + w / 2, first + 2 + number * 21, 14, "middle")
            self._parts.append(f'<path fill="{self.theme.soft}" d="{outline}"/>')

    def line(self, x: float, top: float, bottom: float) -> None:
        self._parts.append(
            f'<path d="M{x} {top}V{bottom}" stroke="{self.theme.line}" stroke-width="1.5"/>'
        )

    def arrow(
        self, start: float, end: float, y: float, above: str = "", below: Iterable[str] = ()
    ) -> None:
        ahead = 1 if end > start else -1
        color = self.theme.line
        self._parts.append(
            f'<path d="M{start} {y}H{end - 8 * ahead}" stroke="{color}" stroke-width="1.5"/>'
            f'<path d="M{end} {y}l{-10 * ahead} -5v10z" fill="{color}"/>'
        )
        middle = (start + end) / 2
        if above:
            self.words(middle, y - 9, above)
        for number, line in enumerate(below):
            self.words(middle, y + 20 + number * 18, line)

    def svg(self, height: float, description: str) -> str:
        parts = "\n".join(self._parts)
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {height}" fill="none"'
            f' role="img"><title>{escape(description)}</title>\n{parts}\n</svg>\n'
        )


def who_is_who(picture: Picture) -> str:
    picture.box(
        (1, 1, 214, 134), "The screen", ("A page in your browser,", "later Unreal Engine 5")
    )
    picture.box((1, 175, 214, 134), "Bots", ("Command the aliens",))
    picture.box(
        (345, 1, 190, 308),
        "SimMediator",
        ("Runs the turns", "Saves and loads", "Tells each team only", "what it knows"),
    )
    picture.box(
        (660, 1, 199, 308),
        "Sim engine",
        ("Knows every rule", "Decides what happens", "Draws nothing"),
        accent=True,
    )
    for y, team in ((48, "your team"), (222, "the aliens")):
        picture.arrow(219, 341, y, above="Orders")
        picture.arrow(341, 219, y + 24, below=(f"What {team}", "learned"))
    picture.arrow(539, 656, 142, above="Every order")
    picture.arrow(656, 539, 166, below=("Everything", "that happened"))
    return picture.svg(
        310,
        "The screen and the bots send orders to the SimMediator, which passes them to the sim"
        " engine and tells each team only what it learned.",
    )


def one_order(picture: Picture) -> str:
    left, middle, right = 105, 430, 755
    for x, name in ((left, "UI subsystem"), (middle, "SimMediator")):
        picture.box((x - 104, 1, 208, 50), name)
        picture.line(x, 51, 478)
    picture.box((right - 104, 1, 208, 50), "Sim engine", accent=True)
    picture.line(right, 51, 478)
    picture.arrow(left, middle, 95, above="Vega, shoot that alien")
    picture.arrow(middle, right, 130, above="The same order")
    picture.box(
        (right - 104, 150, 208, 118),
        "Battle::submit",
        ("Is it allowed?", "Rolls the dice", "Changes the battle"),
        accent=True,
    )
    picture.arrow(
        right, middle, 292, above="Everything that happened", below=("and what each team learned",)
    )
    picture.box((middle - 104, 330, 208, 92), "Then", ("Lets the bots play", "Saves the battle"))
    picture.arrow(
        middle, left, 446, above="What your team learned", below=("and what it can do now",)
    )
    return picture.svg(
        480,
        "The UI subsystem sends an order to the SimMediator. The sim engine checks it, carries it"
        " out and returns all events. The SimMediator lets the bots play, saves the battle, and"
        " returns what the person's team learned and can do now.",
    )


def inside_a_battle(picture: Picture) -> str:
    picture.frame(1, 1, 858, 398)
    picture.title(20, 30, "Battle", anchor="left")
    picture.box(
        (20, 48, 190, 158),
        "BattleSetup",
        ("Seed, rules, map", "and units at the start", "Never changes"),
    )
    picture.box(
        (20, 222, 190, 158),
        "Orders so far",
        ("With the setup, they", "give everything else", "again"),
    )
    picture.frame(230, 48, 610, 332)
    picture.title(248, 77, "BattleState", anchor="left")
    picture.box((248, 95, 150, 126), "SeededRandom", ("Rolls the dice,", "from the seed on"))
    picture.box((248, 237, 150, 126), "Turn", ("Its number, and", "who is moving"))
    picture.frame(416, 95, 406, 268, accent=True)
    picture.title(434, 124, "Battlefield", anchor="left")
    picture.box(
        (434, 142, 168, 204),
        "TerrainGrid",
        ("Tiles", "Obstacles", "Ladders and stairs", "Buildings", "Everybody knows it"),
    )
    picture.box(
        (618, 142, 188, 204),
        "Teams",
        ("Units", "Who has fallen", "What the team sees", "and remembers", "Secret from others"),
    )
    return picture.svg(
        400,
        "A battle holds its setup, the orders so far and its state. The state has the dice, the"
        " turn and the battlefield, which is the terrain and the teams.",
    )


PICTURES: dict[str, Callable[[Picture], str]] = {
    "who-is-who": who_is_who,
    "one-order": one_order,
    "inside-a-battle": inside_a_battle,
}

if __name__ == "__main__":
    for name, draw in PICTURES.items():
        for mode, theme in THEMES.items():
            path = Path(__file__).parent / f"{name}-{mode}.svg"
            path.write_text(draw(Picture(theme)), encoding="utf-8", newline="\n")
            print(f"Wrote {path}")
