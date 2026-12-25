"""Say whether a picture from the Unreal game shows its orange box.

build.py asks this after every build, because nobody else looks at the picture then.
"""

from collections import Counter
from itertools import pairwise
from pathlib import Path

from PIL import Image

# How much of the picture the box may take. In ours it is about 5%.
SMALLEST, LARGEST = 0.02, 0.5
# The camera sees the box from above and from a corner, so its outline has six sides. That fills
# about three quarters of the smallest rectangle around it.
FULLEST_OUTLINE = 0.9
# A side of the box counts when it has at least this part of all orange pixels.
SMALLEST_SIDE = 0.05
SIDES = 3
# The red of two sides differs by more than this. Within one side, it differs by one or two.
SAME_SIDE = 4
# Darker than this, a color cannot be told from black.
DARKEST_RED = 40


def is_orange(red: int, green: int, blue: int) -> bool:
    # In any light, orange has clearly more red than green, and more green than blue.
    return red > DARKEST_RED and red > 1.3 * green and green > blue


def what_is_wrong(file: Path) -> str | None:
    """Return why this cannot be a picture of the box, or None when it is one."""
    with Image.open(file) as opened:
        picture = opened.convert("RGB")
    # A pixel is one byte for each of red, green and blue.
    data = picture.tobytes()
    if not any(data):
        return "The picture is black."
    orange = [
        (place, data[start])
        for place, start in enumerate(range(0, len(data), 3))
        if is_orange(*data[start : start + 3])
    ]
    share = len(orange) / (picture.width * picture.height)
    if not SMALLEST <= share <= LARGEST:
        return f"{share:.1%} of the picture is orange. A box takes {SMALLEST:.0%} to {LARGEST:.0%}."

    columns = [place % picture.width for place, _ in orange]
    rows = [place // picture.width for place, _ in orange]
    around = (max(columns) - min(columns) + 1) * (max(rows) - min(rows) + 1)
    if len(orange) / around > FULLEST_OUTLINE:
        return "The orange is a flat rectangle, and not a box seen from a corner."

    # Every side is flat and gets its own amount of light, so nearly all of its pixels have
    # nearly the same red.
    reds = Counter(red for _, red in orange)
    frequent = sorted(red for red, count in reds.items() if count >= SMALLEST_SIDE * len(orange))
    sides = 1 + sum(after - before > SAME_SIDE for before, after in pairwise(frequent))
    if sides < SIDES:
        return f"Shades of orange: {sides}. A box shows {SIDES} sides."
    return None
