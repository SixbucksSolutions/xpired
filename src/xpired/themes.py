"""What each kind of map is made of."""

from typing import NamedTuple

from xpired.drawing import GRASS, TRACK
from xpired.places import farm
from xpired.places.place import Place


class Theme(NamedTuple):
    # Every map has one main place near the middle and is named after it.
    main: tuple[Place, ...]
    others: tuple[Place, ...]
    # The fewest and the most of each. A map picks a number in between.
    more_places: tuple[int, int]
    fields: tuple[int, int]
    woods: tuple[int, int]
    # How often a map has water, in percent.
    water: int
    ground: str
    road: str
    # Whether roads wander over the land instead of running straight.
    winding: bool
    beside_road: str
    # What stands around on open ground. A letter that is there twice is twice as likely.
    clutter: str


FARM = Theme(
    main=(farm.FARMHOUSE, farm.COTTAGE, farm.BARN, farm.STABLE, farm.CHAPEL, farm.RUIN),
    others=(
        farm.COTTAGE,
        farm.SHED,
        farm.GREENHOUSE,
        farm.ORCHARD,
        farm.PEN,
        farm.PADDOCK,
        farm.TRACTOR_YARD,
        farm.GRAVEYARD,
        farm.RUIN,
        farm.BARN,
    ),
    more_places=(1, 3),
    fields=(0, 2),
    woods=(0, 3),
    water=66,
    ground=GRASS,
    road=TRACK,
    winding=True,
    beside_road="by the road",
    clutter="ttbbkkl",
)

THEMES = (FARM,)
