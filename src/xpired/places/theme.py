"""What a kind of map is made of."""

from typing import NamedTuple

from xpired.places.place import Place


class Theme(NamedTuple):
    """The options for one kind of map. Letters are explained in `xpired/drawing.py`.

    In a string of things to pick from, a letter that is there twice is twice as likely.
    """

    # Every map has one main place near the middle and is named after it, followed by `where`.
    main: tuple[Place, ...]
    others: tuple[Place, ...]
    where: str
    ground: str
    road: str
    # What leads from a door to the road, and the pavement along a street.
    path: str
    # What stands around on open ground.
    clutter: str
    # Whether the roads are straight streets instead of tracks that wander over the land. When
    # `road` is water, these are canals with bridges made of `path`.
    streets: bool = False
    # What stands on the streets.
    parked: str = ""
    # How many of each a map tries to fit in, from the first number up to the second. There can be
    # fewer when there is no room. The main place is not one of `more_places`.
    more_places: tuple[int, int] = (1, 3)
    fields: tuple[int, int] = (0, 0)
    woods: tuple[int, int] = (0, 0)
    # How often a map tries to add a stream or a creek, in percent. Nobody can wade through a
    # stream except at its fords, and a creek runs in a ditch. Both are equally likely, unless
    # only one of them has a name below. Then it is always that one.
    water: int = 0
    # Clutter goes on open ground wherever nothing else stands within this many tiles and the
    # ground there is level. Each map picks a number, from the first up to the second.
    spacing: tuple[int, int] = (1, 2)
    # What woods are made of, what stands in a field and what a field has around it.
    trees: str = "tttb"
    crops: str = "hhc"
    borders: str = "eefs"
    # What a map is named after instead of `where` when it has one of these. Water comes before
    # woods, and woods count from two on.
    by_stream: str = ""
    by_creek: str = ""
    in_woods: str = ""
