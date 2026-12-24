"""What a kind of map is made of."""

from typing import NamedTuple

from xpired.places.place import Place


class Theme(NamedTuple):
    """Everything that makes one kind of map, such as a farm or a harbor.

    A place is on no map until a theme lists it. After changing one, run `uv run xpired data`,
    because the sim engine in Rust reads themes and places from the file that this command writes.

    `ground`, `road` and `path` are one letter each, from `TERRAIN` in `xpired/drawing.py`. The
    strings of things to pick from have letters from `BLOCKS`, except `borders`, which has letters
    from `WALLS`. Each pick takes one of the letters, and all are equally likely. So one that is
    there twice, as the t in `ttb`, comes up twice as often. The same goes for a place that is in a
    list twice.
    """

    # Every map has one main place near the middle and is named after it, followed by `where`, as in
    # "Windmill by the road".
    main: tuple[Place, ...]
    # What can stand around it. The same place is never on a map twice.
    others: tuple[Place, ...]
    where: str
    # What the open land is made of.
    ground: str
    road: str
    # What leads from a door to the road. It is also the pavement along a street.
    path: str
    # What stands around on open ground, for people to hide behind.
    clutter: str
    # Whether the roads are straight streets instead of tracks that wander over the land. When
    # `road` is water, these are canals with bridges made of `path`.
    streets: bool = False
    # What stands on the streets, or floats on the canals. Without `streets`, it is never used.
    parked: str = ""
    # How many of each a map tries to fit in, from the first number up to the second. There can be
    # fewer when there is no room. The main place is not one of `more_places`.
    more_places: tuple[int, int] = (1, 3)
    fields: tuple[int, int] = (0, 0)
    woods: tuple[int, int] = (0, 0)
    # How often a map tries to add a stream or a creek, in percent. Nobody can wade through a stream
    # except at its fords, and a creek runs in a ditch. Both are equally likely, unless only one of
    # `by_stream` and `by_creek` has a text. Then it is always that one.
    water: int = 0
    # Clutter goes on open ground wherever nothing else stands within this many tiles and the ground
    # there is level. Each map picks a number, from the first up to the second. A higher one means
    # emptier land.
    spacing: tuple[int, int] = (1, 2)
    # What woods are made of. It does not have to be trees.
    trees: str = "tttb"
    # What stands in a field. The crops on its ground come by themselves.
    crops: str = "hhc"
    # What a field has around it. Each field picks one.
    borders: str = "eefs"
    # What a map is named after instead of `where` when it has one of these. Water comes before
    # woods, and woods count from two on.
    by_stream: str = ""
    by_creek: str = ""
    in_woods: str = ""
