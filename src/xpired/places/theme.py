"""What a kind of map is made of."""

from typing import NamedTuple

from xpired.places.place import Place


class Theme(NamedTuple):
    main: tuple[Place, ...]
    others: tuple[Place, ...]
    where: str
    ground: str
    road: str
    path: str
    clutter: str
    streets: bool = False
    parked: str = ""
    more_places: tuple[int, int] = (1, 3)
    fields: tuple[int, int] = (0, 0)
    woods: tuple[int, int] = (0, 0)
    water: int = 0
    spacing: tuple[int, int] = (1, 2)
    trees: str = "tttb"
    crops: str = "hhc"
    borders: str = "eefs"
    by_stream: str = ""
    by_creek: str = ""
    in_woods: str = ""
