"""Honolulu: houses with thin wooden walls, apartments, small shops and what lies by the beach."""

from xpired.drawing import GRASS, PAVEMENT, SAND, STREET
from xpired.places.place import draw
from xpired.places.theme import Theme

PLANTATION_COTTAGE = draw(
    "Plantation cottage",
    """
+y+w+y+(+y+w+
yu  yn   ?  y
+   +       +
w   y    d  w
+   +       +
y           y
+y+w+<+w+w+y+
iQ       d  i
+           +
i  j
+i+i+ +i+i.i+
s. . . . . bs
+s+s+s+ +s+s+
""",
    roof=True,
    steep=True,
)

CARPORT_HOUSE = draw(
    "Carport house",
    """
+y+w+y+w+y+y+y+
yu  yx  yc   cy
+   +   +y+ +y+
w
+   +   +     +
y   yd  yv   v
+y+ +   +     +
yu  yQ  w
+y+w+w+ +y+ + +
sL . . . . . .
.     . +     +
sJ . . bs. . .
+s+s+ +s+ + + +
""",
    roof=True,
)

COURTYARD_WALK_UP = draw(
    "Courtyard walk-up",
    """
+-+w+-+-+w+-+-+w+-+
|u   n|u   x|n   u|
+     +     +     +
w     |           w
+-+(+-+w+(>->-+(+-+
           U U    i
+-+-+i+i+ +i.i+-+-+
|n  |. . . . J|  u|
+   +         +   +
w   (. ~ ~ ~ .(   w
+-+-+         +-+-+
w   (. ~ ~ ~ .(   w
+   +       . +   +
|u  |L . . . J|  x|
+-+w+s+s+ +s+s+w+-+
""",
    """
+-+w+-+-+w+-+-+w+-+
|u   x|u   n|    u|
+     +     +     +
w     |     (    nw
+-+(+-+w+(+-+-+(+-+
i          : :    i
+ + +i+i+i+i+i+ + +
 L . . . . . . . .
+ + + + + + + + + +
 . . . . . . . . .
+ + + + + + + + + +
 . . . . . . . . .
+ + + + + + + + + +
 . . . . . . . . .
+ + + + + + + + + +
""",
    roof=True,
)

PLATE_LUNCH_COUNTER = draw(
    "Plate lunch counter",
    """
+-+w+-+     . +
|x   x|L . . J
+     +       +
   ?  w      I
+     +       +
w  n  w  d   d
+     +       +
|  ?  w
+     +       +
|        d   I
+w+-+-+ +i+i+ +
""",
    roof=True,
)

SURF_SHACK = draw(
    "Surf shack",
    """
+y+y+y+
yx   xy.
+     + +
w      .
+     +f+
yn n  y.
. + + .f+
 j . . J
+ + + + +
""",
    roof=True,
    steep=True,
    yard=SAND,
)

BEACH_PAVILION = draw(
    "Beach pavilion",
    """
+-+w+ + +s+s+ + +
|      I       I
+   +           +
w  n|    d   d  s
+-+-+           +
w  n|
+   +           +
|        d   d  s
.-+-+           +
 J .   I       I
+ + + + +s.s+ . +
 . . . . . J . &
+ + + + + + + + +
""",
    roof=True,
    steep=True,
    yard=SAND,
)

SHOPPING_ROW = draw(
    "Shopping row",
    """
+-+(+-+-+(+-+(+-+ +
|x   x|q  |x   x|L
+     +   +     + +
w     |   |     w.
+     +   +     + +
|  n      |n   d|.
+g+g+<+g+<+g+<+g+ +
 I     I       I .
+ . + + + . + + + +
 . vs. .s. vs. . .
+ + + + + + + + + +
""",
    roof=True,
    yard=PAVEMENT,
)

BOAT_RAMP = draw(
    "Boat ramp",
    """
+ +i+ + + + +
 ~   ~ ~ ~ ~
+ + + + + + +
 ~i  N     ~
+s+ +s+ + +s+
 J     N   o
+ + + + + + +
       V
+ + + + + + +
   V     V
+ + + + + + +
 J N     N v
+s+s+ + +s+s+
""",
    roof=False,
    yard=SAND,
)

FOOD_TRUCK_LOT = draw(
    "Food truck lot",
    """
+y+y+y+ +y+y+
yV G V   V  y
+           +

+           +
   d   d   Vy
+           +

+           +
 J   d   Z Vy
+s+s+ + +s+s+
""",
    roof=False,
    yard=PAVEMENT,
)

BANYAN_PARK = draw(
    "Banyan park",
    """
  +s+s+ +s+s+
  s      j  s
+s+         +s+
s      t      s
+             +
   t     t
+             +
s    t t      s
+             +
       t   t  s
+             +
s  j t        s
+s+         +s+
  s  j      s
  +s+s+ +s+s+
""",
    roof=False,
)

TARO_PATCH = draw(
    "Taro patch",
    """
+s+s+ +s+s+s+s+
s~ ~m  ~ ~ ~ ~s
+   +         +
s~ ~   ~ ~ ~ bs
+ +m+ +m+ +m+m+

+m+ +m+m+ +m+ +
s~ ~ ~ ~m  ~ ~s
+       +     +
sb ~ ~ ~   ~ ~s
+s+s+s+s+ +s+s+
""",
    roof=False,
)

CANOE_BEACH = draw(
    "Canoe beach",
    """
+ + + + + + + +
 J     J j
+ + + + + + + +
   N.N.N     J
+ + + + + + + +
 x         N
+ + + + + +.+ +
 N.N.N J   N
+ + + + + +.+ +
 ~ ~ ~     N ~
+ + + + + + + +
""",
    roof=False,
    yard=SAND,
)

THEME = Theme(
    main=(
        COURTYARD_WALK_UP,
        CARPORT_HOUSE,
        PLANTATION_COTTAGE,
        SHOPPING_ROW,
        BEACH_PAVILION,
        PLATE_LUNCH_COUNTER,
        BANYAN_PARK,
        CANOE_BEACH,
        BOAT_RAMP,
    ),
    others=(
        COURTYARD_WALK_UP,
        PLANTATION_COTTAGE,
        CARPORT_HOUSE,
        SURF_SHACK,
        PLATE_LUNCH_COUNTER,
        BEACH_PAVILION,
        SHOPPING_ROW,
        BOAT_RAMP,
        FOOD_TRUCK_LOT,
        BANYAN_PARK,
        TARO_PATCH,
        CANOE_BEACH,
    ),
    where="on the south shore",
    by_stream="by the stream",
    by_creek="by the ditch",
    ground=GRASS,
    road=STREET,
    path=PAVEMENT,
    clutter="JJJbbkkD",
    streets=True,
    parked="vvvV9",
    more_places=(4, 6),
    fields=(0, 1),
    crops="bbJ",
    borders="s",
    woods=(0, 1),
    trees="JJJJb",
    water=25,
)
