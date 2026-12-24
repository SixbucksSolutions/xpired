"""An old lagoon city: canals for streets, stone bridges, tight alleys and a palace."""

from xpired.drawing import COBBLES, DECK, GRASS, WATER
from xpired.places.place import Place, draw
from xpired.places.theme import Theme

MOORING_POST = "I"


def _jetty(name: str, drawing: str) -> Place:
    """Draw a wooden jetty.

    `draw` knows only one kind of ground outdoors, and here some of it is planks. A tile with a
    dot, or with one in the corner above it and to its left, is part of the jetty. A mooring post
    stands in the water if there is a `~` anywhere in its row.
    """
    place = draw(name, drawing, roof=False)

    def ground(x: int, y: int) -> str:
        above, row = place.rows[2 * y : 2 * y + 2]
        if row[2 * x + 1] == MOORING_POST and WATER in row:
            return WATER
        planks = GRASS in (row[2 * x + 1], above[2 * x])
        return DECK if planks else place.ground[y][x]

    floor = ("".join(ground(x, y) for x in range(len(row))) for y, row in enumerate(place.ground))
    return place._replace(ground=tuple(floor))


PALACE = draw(
    "Palace",
    """
+-+-+-+i+ +i+-+-+-+
|u  |. . . . .|  x|
+   +   .     +   +
w   (. . W . L|   w
+-+ +-+w+ +w+-+ +-+
wQ    |j         x|
+     + ^   +     +
|        U M|  d  w
+     + ^   +     +
|  d  |I U I|     |
+     +     +     +
w    u|     |x    w
+w+-+w+w+(+w+w+-+w+
 ~ ~ ~ . . . ~ ~ ~
      +i+ +i+
 ~ N ~ ~i.i~ ~ N ~
        + +
""",
    """
+-+-+         +-+-+
|u  |. . . . .|  x|
+   +         +   +
w   w. . . . .w   w
+-+(+-+w+-+w+-+(+-+
w     |     |     w
+     +     +     +
|     (  :  (     |
+     +     +     +
w  u  |  :  |Q    w
+     +     +     +
|x    |     |x   d|
+w+-+w+w+w+w+w+-+w+
 . . . . . . . . .
+ + + + + + + + + +
 . . . . . . . . .
+ + + + + + + + + +
""",
    roof=True,
)

WASHDAY_ALLEY = draw(
    "Washday alley",
    """
+-+w+-+   +w+-+
|u    |. .|  x|
+     +{+ +   +
w      . .|   w
+-+ +-+ +{+   +
|    d|. .    |
+-+w+-+   +-+ +
          |B  w
+-+-+ +   +   +
|x    |L .|
+     +{+ +   +
w    d|. .wB  |
+w+ +w+   +w+ +
""",
    roof=True,
)

ARCADE = draw(
    "Arcade",
    """
+w+-+ +-+w+-+ +-+-+
|B    |x   x| |  x|
+     +     + +   +
|n n  |  d  |     w
+     +     + +   +
w     |     | |d  |
+w+ +w+w+w+ + +w+ +
       j
+                 +
 I   I   I   I   I
+ .   + .   .   + +
 . d . . d . Z . L
+ + + + + + + + + +
""",
    roof=True,
)

FISH_HALL = draw(
    "Fish hall",
    """
+ +s+s+ + + + +
 I   3 I     I|.
+             +
s        c    |.
+             +
 I 3   I   n I|.
+             +
     n         .
+             .
 I   3 I     I|c
+i+i+i+ + + +i+ +
 ~ N ~ ~i. .i~ .
        + + +
""",
    roof=True,
    steep=True,
)

BOATYARD = draw(
    "Boatyard",
    """
+ .s.s+s+y+w+y+ +y+
s. E E .yx       ?y
+ .     +         +
s. N . .y    N    w
+       +         +
s. . . .         dy
+ .     +         +
s. N . .y  I   I  y
+   .   + .       +
 . . B . . N . . .
+s+s+s+s+ + + +s+s+
 ~ N ~ ~ . . . ~ ~
+ + + + + + + + + +
 ~ ~ ~ ~ ~ ~ ~ N ~
+ + + + + + + + + +
""",
    roof=True,
    steep=True,
)

GLASS_WORKSHOP = draw(
    "Glass workshop",
    """
  +-+-+ +
 .|     |
  +     +
 L|  @ ?|
  +     +
 .|     w
  +     +
 .wx d  |
  +g+g+ +
""",
    roof=True,
)

BRIDGE_CORNER = draw(
    "Bridge corner",
    """
+-+-+-+ + + + + + +
|t    |  ~ ~   3
+   +{+ +s+s+ + + +
|                j
+-+ +-+ +s+s+ + + +
 Z      s~ N   t
+s+ +s+s+ + + + + +
 ~s s~ ~ ~ ~s  R
+s+ +s+s+ + + + + +
 c       ~ ~s    c
+ + + + +s+s+ + + +
     P         B
+ + + + +s+s+ + + +
 B     Zs~ ~     1
+ + + + + + + + + +
""",
    roof=False,
)

WELL_SQUARE = draw(
    "Well square",
    """
+ + + + + +
 t     3
+ + + + + +
     W   j
+ + + + + +

+ + + + + +
 j   1   t
+ + + + + +
""",
    roof=False,
)

WALLED_GARDEN = draw(
    "Walled garden",
    """
+-+ +-+s+-+
|t   D   t|
+   +:+:+ +
|        D|
+         +
s  j F
+         +
|D       t|
+-+s+ +-+-+
""",
    roof=False,
)

WATERBUS_STOP = _jetty(
    "Waterbus stop",
    """
+i+ +i+ +i+
 ~i.i~i.i~
+ + .w+ + +
 ~w. j .w~
+ +   + + +
 ~i. . .i~
+ +i+ +i+ +
 I ~ N ~ I
+ + + + + +
""",
)

GONDOLA_LANDING = _jetty(
    "Gondola landing",
    """
+ + + + + +
 j   1   Z
+s+ +s+ +s+
 ~ . N . ~
+ + + + + +
 N . ~ . N
+ + + + + +
 ~ . ~ I ~
+ + + + + +
""",
)

NARROW_HOUSE = draw(
    "Narrow house",
    """
  +-+(+-+
 .|x    |
  +     +
 .w    Q|
  + +-+-+
 .|     |
  +     +
 .w  d  w
  +     +
 .|    B|
  +w+(+w+
 . ~i.i~
    + +
""",
    roof=True,
    steep=True,
)

THEME = Theme(
    main=(PALACE, ARCADE, FISH_HALL, BOATYARD, WASHDAY_ALLEY, BRIDGE_CORNER),
    others=(
        PALACE,
        ARCADE,
        FISH_HALL,
        WASHDAY_ALLEY,
        NARROW_HOUSE,
        GLASS_WORKSHOP,
        WELL_SQUARE,
        WALLED_GARDEN,
        WATERBUS_STOP,
        GONDOLA_LANDING,
    ),
    where="on the lagoon",
    ground=COBBLES,
    road=WATER,
    path=COBBLES,
    clutter="ZZccRRjdB",
    streets=True,
    parked="NNNNI",
    more_places=(4, 7),
)
