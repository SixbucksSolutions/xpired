"""A village on a small Greek island: thick white houses, stepped lanes and low stone walls."""

from xpired.drawing import COBBLES, SAND
from xpired.places.place import draw
from xpired.places.theme import Theme

STEPPED_LANE = draw(
    "Stepped lane",
    """
  +-+w+-+ + +-+w+-+
 L|u    |. .|x   u|
  +     +   +     +
 .w               |
  +     +   +     +
 .|x   d|. .|  d  |
  +-+ +-+s+ +-+ +-+
 . . . . . .w    n|
  +-+w+-+-+ +     +
 .|u     ?|.|    Q|
  +       + +     +
 .w               w
  +       + +-+ +-+
 .   d   x|. . . .s
  +-+w+-+-+s.     +
s. . . . . . Z . .s
+ .               +
s. 0 . . . . . . .
+s+s+ +s+s+ +s+s+s+
""",
    roof=True,
)

STACKED_HOUSE = draw(
    "Stacked house",
    """
+s+s+ +-+w+-+ + +
s. . .|u    |. .
.     +     +s+s+
s0 . .(     (. .s
+     +     + . +
s. . .|    x|. 0s
+ +-+-+-+ +-+   +
 .|    n|   |. .
+ +     < < +-+ +
 L|      U U  |.
+ +           + +
 .wu          w.
+ +-+(+     +-+ +
s. . .|x    |. .
.     +-+(+w.
s0 . . . . . t .s
+s+s+s+ +s+s+s+s+
""",
    """
+ + + + + + + + +
 . . . . . . . .
+ + + + + + + + +
 . . . . . . . .
+ + + + + + + + +
 . . . . . . . .
+ +-+w+-+(+-+   +
 .|x        |. .
+ +         +-+ +
 .|      : :  |.
+ +-+(+       + +
 .w   |       w.
+ +-+w+-+w+(+-+ +
 . . . . . . . .
+ + + + + + + + +
 . . . . . . . .
+ + + + + + + + +
""",
    roof=True,
)

HARBOR_TAVERN = draw(
    "Harbor tavern",
    """
  +-+(+-+w+-+ + + +
 L|?  |  d  |. . .
  +   +     + . + +
 .|x  w     <. t .
  +   +     + + + +
 .|        d|. . .
  +-+w+<+-+w+ + + +
 . . . . . . . . .
  .:+:+ + .:+:+ + +
:. d . . . d . . .:
+ + + . + + + . + +
 . . . d . . . d .
+s+s+ . + +s+s+ +s+
 ~ ~ ~ N ~ ~ ~ . ~
+ . + + + + . + + +
 ~ N ~ ~ ~ ~ N . ~
+ + + + + + + + + +
""",
    roof=True,
)

VINE_COURTYARD = draw(
    "Vine courtyard",
    """
  +-+w+-+(+w+-+
 L|u  |n     ?|
  +   +       +
 .w           |
+s+-+(+-+w+   +
s. . . . .|   |
.   .     +   +
s0 . d . .(  u|
+   .:+:.:+w+-+
 . . I . I . .
+         .   +
s. . . . . W .s
+s+s+ +s+s+s+s+
""",
    roof=True,
)

BOATHOUSE_ROW = draw(
    "Boathouse row",
    """
  +-+ +w+-+-+ +
 L|x  |   |   |
  +   +   +   +
 .|  N|  N   P|
  +   +   +   +
 .|   |   |  Nw
  +y+ + +y+ +y+
 . . . . . . .
+ + + + + . + +
 ~ ~ . ~ ~ N ~
+ + + + + + + +
 ~ ~ . ~ ~ ~ ~
+ + + + + + + +
""",
    roof=True,
)

WHITEWASHED_HOUSE = draw(
    "Whitewashed house",
    """
+-+w+-+ + +
|u     . .
+     +-+w+
w         |
+-+(+-+   +
s. . L|x  |
.     +   +
s0 . .(   w
+s+ +s+-+-+
""",
    roof=True,
)

HILL_CHAPEL = draw(
    "Hill chapel",
    """
+ + +-+ + +
 . .|a|. .
+s+-+ +-+s+
s.|     |.s
+ +     + +
s.w  j  w.s
+ +     + +
s.|     (.
+ +-+(+-+ +
s. . . . .s
+ .     . +
s. t . . js
+s+s+ +s+s+
""",
    roof=True,
    steep=True,
)

RUINED_MILL = draw(
    "Ruined mill",
    """
+ + +-+-+s+ +
    |     sk
+ +-+     +-+
  |    r    |
+ +         +
  |    I
+ +         +
  s  r      |
+ +-+     +s+
 E  s    r|
+ + +-+ +-+ +
     r     k
+ + + + + + +
""",
    roof=False,
)

THRESHING_FLOOR = draw(
    "Threshing floor",
    """
+ +s+s+ +s+ +
 hs       s
+s+       +s+
s           s
+           +
s    h      s
+           +
       h
+           +
s           s
+s+       +s+
  s  l    sR
+ +s+ +s+s+ +
""",
    roof=False,
)

OLIVE_TERRACE = draw(
    "Olive terrace",
    """
8s8s8s8 8s8s8s+
s  t   b   t  s
4 4 4 4 ^ 4 4 +
   t       k
4 4 4 4 4 4 4 +
s      t     ts
+ ^ + + + + + +
s    t     t  s
+             +
s0       b
+s+s+s+s+s+ +s+
""",
    roof=False,
)

FISHING_QUAY = draw(
    "Fishing quay",
    """
+s+s+s+s+ +s+s+s+s+
     P         B
+ + + + + + + + + +
 c         j     P
+ + + + + + + + + +
 ~ ~ ~ N   N ~ ~ ~
+ + + + + + + + + +
 ~ N ~ ~   ~ ~ N ~
+ + + + + + + + + +
 ~ ~ ~ ~   N ~ ~ ~
+ + + + + + + + + +
   N N   P     N
+ + + + + + + + + +
""",
    roof=False,
)

PLANE_TREE_SQUARE = draw(
    "Plane tree square",
    """
+s+s+ +s+s+s+ +
s0         d
+   +s+ +s+   +
s   s     s   s
+   +     +   +
       t     Ws
+   +     +   +
s   s     s
+   +s+s+s+   +
sd           ds
+             +
 Z   j   9   Z
+s+s+ + +s+s+s+
""",
    roof=False,
)

THEME = Theme(
    main=(
        STEPPED_LANE,
        STACKED_HOUSE,
        HARBOR_TAVERN,
        VINE_COURTYARD,
        BOATHOUSE_ROW,
        RUINED_MILL,
        FISHING_QUAY,
    ),
    others=(
        VINE_COURTYARD,
        BOATHOUSE_ROW,
        WHITEWASHED_HOUSE,
        STACKED_HOUSE,
        HILL_CHAPEL,
        RUINED_MILL,
        THRESHING_FLOOR,
        OLIVE_TERRACE,
        PLANE_TREE_SQUARE,
    ),
    where="in the Cyclades",
    ground=SAND,
    road=COBBLES,
    path=COBBLES,
    clutter="kkkrrbbbtt6",
    more_places=(3, 5),
    fields=(3, 6),
    woods=(0, 1),
    trees="ttbk",
    crops="tkb",
    borders="sssm",
)
