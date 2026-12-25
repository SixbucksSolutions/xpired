"""How different two colors look, whatever light falls on them."""

from math import dist

type Color = tuple[int, int, int]

# Up to here, sRGB grows in a straight line.
NEARLY_BLACK = 0.04045


def tint(color: Color) -> tuple[float, float]:
    """Return where a color is between green and red, and between blue and yellow.

    These are `a` and `b` of the color space Oklab, https://bottosson.github.io/posts/oklab, in
    which colors that look alike are close together. It keeps the brightness apart, as `L`, and this
    leaves it out, because light and shade change it on every side of a thing.
    """
    red, green, blue = (part / 255 for part in color)
    red, green, blue = (
        part / 12.92 if part <= NEARLY_BLACK else ((part + 0.055) / 1.055) ** 2.4
        for part in (red, green, blue)
    )
    long = (0.4122214708 * red + 0.5363325363 * green + 0.0514459929 * blue) ** (1 / 3)
    medium = (0.2119034982 * red + 0.6806995451 * green + 0.1073969566 * blue) ** (1 / 3)
    short = (0.0883024619 * red + 0.2817188376 * green + 0.6299787005 * blue) ** (1 / 3)
    return (
        1.9779984951 * long - 2.4285922050 * medium + 0.4505937099 * short,
        0.0259040371 * long + 0.7827717662 * medium - 0.8086757660 * short,
    )


def apart(one: Color, other: Color) -> float:
    """Return how far two tints are apart. Pure red and pure green are 0.46 apart."""
    return dist(tint(one), tint(other))
