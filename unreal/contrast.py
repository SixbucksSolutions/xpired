"""How well one can tell two colors apart, as WCAG 2.2 measures it.

These are the rules for web pages that everybody can read: https://www.w3.org/TR/WCAG22. They
compare the luminance, which is how bright a color is.
"""

type Color = tuple[int, int, int]

# Between black and white
HIGHEST_CONTRAST = 21.0
# Up to here, sRGB grows in a straight line.
NEARLY_BLACK = 0.04045


def color_of(text: str) -> Color:
    """Read a color as a web page has it, without the #."""
    red, green, blue = bytes.fromhex(text)
    return red, green, blue


def luminance(color: Color) -> float:
    """Return how bright a color is, from 0 for black to 1 for white."""
    red, green, blue = (
        part / 12.92 if part <= NEARLY_BLACK else ((part + 0.055) / 1.055) ** 2.4
        for part in (each / 255 for each in color)
    )
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast(one: Color, other: Color) -> float:
    darker, brighter = sorted((luminance(one), luminance(other)))
    return (brighter + 0.05) / (darker + 0.05)
