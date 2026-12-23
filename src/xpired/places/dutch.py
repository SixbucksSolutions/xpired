"""The Dutch polder: mills, long farms and brick villages between ditches and canals."""

from xpired.drawing import COBBLES, DIRT, GRASS, WATER
from xpired.places.place import draw
from xpired.places.theme import Theme

POLDER_MILL = draw(
    "Polder mill",
    """
  +-+w+-+     .
 .|     |. . . t
+-+     + +
       d  |. . .
+ ^       +i+ +i+
w  U I q q|~i.i~
+ ^       +   +
|  U       . . .
+-+     .-+
 .|  u B|R . . .
  +-+-+w+   +y.y+
 . .i~i. . .y. Ey
    + . .
 . . ~ D D . . .
      +e+e+ +e+e+
""",
    """
  +-+w+-+
 .|  P  |. . . .
+-+     +-+
|         |. . .
+         +
w  : I q  w. . .
+         +
|  :      |. . .
+-+     +-+
 .|    u|. . . .
  +-+w+-+
 . . . . . . . .
+ + + + + + + + +
 . . . . . . . .
+ + + + + + + + +
""",
    roof=True,
    steep=True,
)

FRISIAN_FARMHOUSE = draw(
    "Frisian farmhouse",
    """
  .     +-+-+w+-+-+
 . t . .|h h     h|
+w+-+w+-+         +
w   |n  |h
+   +   +         +
(  d    (    R
+   +(+-+         +
|  u|. .|  I   I  |
+w.-+   +         +
 . W . .          )
        +         +
 ~ ~ ~ .| f fhf f |
        +-+w+-+w+-+
""",
    roof=True,
    steep=True,
)

STOLP_FARMHOUSE = draw(
    "Stolp farmhouse",
    """
+-+w+-+-+w+ + +
|             |
+             +
w    I h I    w
+f+           +
|h   h       R|
+f+           +
)    I h I    |
+-+(+-+-+-+   +
w     |u  (   w
+     +   +   +
|  d      |   |
+w+ .w+w.-+-+-+
 . . j . t . .
    + +
 ~ ~i.i~ ~ ~ ~
    + +
""",
    roof=True,
    steep=True,
)

CANAL_HOUSES = draw(
    "Canal houses",
    """
    +-+w+ .
 . .|n  |. K .f. .
+ +-+   +(+-+(.
|n  |   | |x  |D .
+   +-+ + +   +-+(+
w   |     |   |   w
+ +-+   + +-+ + +-+
|   |u  | |  d|  u|
+   +   + +   +   +
|  Q|   |     |   |
+(.w+(.w+(+w+(.w+(+
 . . . K . . . j .
+i+i+ +i+ +i+i+ +i+
 ~ ~ ~ ~i.i~ ~ ~ ~
        + +
""",
    roof=True,
    steep=True,
    yard=COBBLES,
)

ALMSHOUSE_COURT = draw(
    "Almshouse court",
    """
+-+-+w+-+ +-+w+-+-+
|u  |x       x|  u|
+   +         +   +
w      d   d      w
+-+-+w+-+ +-+w+-+-+
|  x|. . . . .w   |
+   + .e+ +e+ +   +
(   (.et . .e.|   w
+-+-+   .     +   +
|u  w. . W . .(  d|
+   +     .   +-+-+
w   |.e. . te.(   (
+   + +e+ +e+ +   +
|  d . . . . .|x u|
+-+w+s+s+ +s+s+w+-+
""",
    roof=True,
    steep=True,
)

BULB_NURSERY = draw(
    "Bulb nursery",
    """
+-+w+-+-+   .   .
|c c    |L . P . V
+       +-+ +g+g+g+
   x x  |    D D Dg
+       +         +
w  x x  |         g
+       +         +
|          D D D  g
+       +         +
w  x x  |         g
+       +         +
|P     c|  D D D Dg
+-+ +w+-+ +g+g+g+g+
""",
    roof=True,
    yard=COBBLES,
)

CANAL_LOCK = draw(
    "Canal lock",
    """
.e+e+-+w+-+ .   .
eD .|u  |n  |t . K
+   +   +   +
e. .w   |   |L . .
+   +   +   +
 . .|      d|. . .
.   + .w+w+w+   .
 t . . j . . . . Z
+i+i+ +s+s+s+ +i+i+
 ~ ~i. ~ ~ ~ .i~ ~
    +         +
 ~ ~i. ~ ~ ~ .i~ ~
.   + .s+s+s+ . .
 N . . c . . . P t
    + + + + + +
""",
    roof=True,
    yard=COBBLES,
)

BULB_FIELD = draw(
    "Bulb field",
    """
+ + + + + + + +
 D D   D D D D
+ + + + + + + +
 ~ ~   ~ ~ ~ ~
+ + + + + + + +
     D D     c
+ + + + + + + +
 ~ ~ ~ ~ ~   ~
+ + + + + + + +
 D D D D D   D
+ + + + + + + +
""",
    roof=False,
    yard=DIRT,
)

DIKE_BEND = draw(
    "Dike bend",
    """
+ 4 4 4 4 4 + +
 t
4 4 + + + 4 4 +
       t
4 + + + + + 4 +
     ~ ~ ~
4 + + + + + 4 +
   ~ ~ ~ ~
4 + + + + + 4 +
     ~ ~ N
^ + + + + + ^ +
     t     t
+ + + + + + + +
""",
    roof=False,
)

DUCK_DECOY = draw(
    "Duck decoy",
    """
+ + + + + + + +
 t   t       t
+ + + + + +y+ +
  y~ ~  y  ~ ~
+ + + + + + + +
   b ~ ~ ~ ~ t
+ +y+ + + + + +
     ~ ~ ~ N
+ + + + + +y+ +
 t ~ ~ ~ ~
+ + + + + + + +
 ~ ~  y  ~ ~y
+ +y+ + + + + +
 t       t   t
+ + + + + + + +
""",
    roof=False,
)

DRAWBRIDGE = draw(
    "Drawbridge",
    """
+ + + + + + + +
 t           t
+ + + + + + + +
 j N I     I
+i+ +i+   +i+i+
 ~ ~ ~i   i~ ~
+     +   +   +
 ~ ~ ~i   i~ ~
+i+i+i+   +i+ +
     Z     Z K
+ + + + + + + +
 c B         t
+ + + + + + + +
""",
    roof=False,
    yard=COBBLES,
)

BICYCLE_SHED = draw(
    "Bicycle shed",
    """
+y+y+ +y+y+y+
yK K   K K Ky
+           +

+           +
yK   I   I
+           +

+           +
yK   K K   Z
+y+ + + + + +
""",
    roof=False,
    yard=COBBLES,
)

THEME = Theme(
    main=(
        POLDER_MILL,
        FRISIAN_FARMHOUSE,
        STOLP_FARMHOUSE,
        CANAL_HOUSES,
        ALMSHOUSE_COURT,
        BULB_NURSERY,
        CANAL_LOCK,
        BULB_FIELD,
        DIKE_BEND,
        DUCK_DECOY,
        DRAWBRIDGE,
    ),
    others=(
        POLDER_MILL,
        FRISIAN_FARMHOUSE,
        STOLP_FARMHOUSE,
        CANAL_HOUSES,
        BULB_NURSERY,
        CANAL_LOCK,
        BULB_FIELD,
        DIKE_BEND,
        DUCK_DECOY,
        DRAWBRIDGE,
        BICYCLE_SHED,
    ),
    where="in the polder",
    by_creek="by the ditch",
    ground=GRASS,
    road=WATER,
    path=COBBLES,
    clutter="ttttbbbhhR",
    streets=True,
    parked="N",
    more_places=(3, 5),
    fields=(1, 3),
    woods=(0, 1),
    trees="ttb",
    crops="DDDc",
    borders="ef",
    water=35,
)
