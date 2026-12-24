"""Two more houses with stairs, and a field with a door, for the tests that still need them."""

from helpers import ground
from scenes import GROUND_FLOOR, UPSTAIRS
from xpired.places.place import draw

FAR_WEST = ground(1, 5)
HOUSE = draw("House", GROUND_FLOOR, UPSTAIRS, roof=True, steep=True)
STAIRS_TO_THE_ROOF = draw("House", GROUND_FLOOR, roof=True)
