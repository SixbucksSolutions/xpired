"""A cattle and sheep station in the Australian outback: wooden sheds, rails and bare dirt."""

from xpired.drawing import DIRT, TRACK
from xpired.places.place import draw
from xpired.places.theme import Theme

HOMESTEAD = draw(
    "Homestead",
    """
. +i+i+i+ +i+i+i+i+
 oi  j       u    i
+i+-+w+-+<+w+-+w+ +
i |u   x| |Q   x| i
+ +     + +     + +
i w     ( (     w i
+ +-+-+-+ +-+ +-+ +
   ?   n| |x   u| i
+ +     + +     + +
i |     ( |
+ +     + +     + +
i w  d  | (  u  w i
+ +-+w+-+<+w+-+-+i+
i    j     d    i.
+i+i+i+i+ +i+i+i+ +
""",
    roof=True,
    steep=True,
)

SHEARING_SHED = draw(
    "Shearing shed",
    """
+y+y+w+y+w+y+y+w+y+
    i   i   y  c cy
+   +   +   +     +
y           y     y
+i+ +i+ +i+ +     +
y   i   i   y  d  w
+ +i+ +i+ +i+     +
w                qy
+                 +
     B       P
+ +w+ +w+ +w+y+ +y+
i. .i. .i. .i. . .
+   +   +   +
i. . . .i. . . . .
+i+i+ +i+i+ +
""",
    roof=True,
    steep=True,
)

MACHINERY_SHED = draw(
    "Machinery shed",
    """
+y+y+w+y+y+ +y+ +
yB T   n|     y.
+  .    +     +
w  T    |  G  yL
+       +     +
y            By.
+             +
 I   I   I   I
+ + + + + .
 . . . . . v . .
+ + + + + + + + +
""",
    roof=True,
)

SHEARERS_QUARTERS = draw(
    "Shearers' quarters",
    """
+y+w+y+w+y+w+y+w+y+
yu  yu uyu  yx   ?y
+   +   +   +     +
y   y   y   y  d  w
+(+w+(+w+w+(+     +
   j     j     d  y
+i+i+ +i+i+i+     +
 . . . . . .y     (
+ . . . + + +y.w+y+
 . l & l . .   o .
+ + + + + + + + + +
""",
    roof=True,
    steep=True,
)

MEAT_HOUSE = draw(
    "Meat house",
    """
+y+w+y+i+i+
yx    y. .i
+     + . +
   d  y. I
+     +   +
w    B . .i
+y+w+y+ +i+
 . . . . .
+ + + + + +
""",
    roof=True,
    steep=True,
)

AIRSTRIP_HANGAR = draw(
    "Airstrip hangar",
    """
+y+y+w+y+w+y+y+ +
yn n   X      y.
+      .      +
y      X     xy.
+      .      +
w    X.X.X    w.
+      .      +
       X      y.
+             +
yB           Py.
+y+ + + + . +y+ +
 . . . . . B . .
+ + + + + + + + +
""",
    roof=True,
    steep=True,
)

CATTLE_YARD = draw(
    "Cattle yard",
    """
+i+i+i+i+ +i+i+i+i+
i       i         i
+       +         +
     o      i
+       +i+ +i+i+i+
i       i   i  q
+i+ +i+i+   +i+i+i+
i           i     i
+       +i+ +     +
        i      h
+       +         +
i  h        i     i
+i+i+ +i+i+i+i+ +i+
""",
    roof=False,
)

FUEL_STORE = draw(
    "Fuel store",
    """
+s+s+s+s+s+ + +
s  O   O  s
+         + + +
s            B
+         + + +
sB B     Bs  B
+s+s+ +s+s+ + +
   $   $   V.V
+ + + + + + + +
""",
    roof=False,
)

WIND_PUMP = draw(
    "Wind pump",
    """
+ +m+m+ + + +
  m~ ~m
+m+   +m+ + +
m~ ~ ~ ~m  4
+m+   +m+ + +
  m~ ~m
+i+m+m+ +i+ +
i    o     o
+i+i+ +i+i+ +
""",
    roof=False,
)

DRY_CREEK_BED = draw(
    "Dry creek bed",
    """
+ + + + + + + + + +
 t       t
< - - - - + + + + +
       k       t
< - - - - - - ^ - +
     l
+ + + + - - v - > +
   t       t   l
+ + + + + + + + + +
 b         t     k
+ + + + + + + + + +
""",
    roof=False,
)

ROUND_YARD = draw(
    "Round yard",
    """
+ +i+i+i+ + + +
  i     i
+i+     +i+i+i+
i         i  hi
+         +   +
     l        i
+         +   +
i         i  oi
+i+     +i+ +i+
  i     i    t
+ +i+ +i+ + + +
""",
    roof=False,
)

UTE_GRAVEYARD = draw(
    "Ute graveyard",
    """
+f+f+ +f+f+f+f+
fX X   v   B  f
+             +
         X   vf
+             +
f  v     X
+             +
fP     v     Xf
+f+f+f+f+ +f+f+
""",
    roof=False,
)

# The slope at the top of the drawing rises to a cliff, 8 high. The two tiles at its left end are a
# ledge only 4 high, so people can climb down there.
QUARRY_EDGE = draw(
    "Quarry edge",
    """
v v v v v v v +

v v v v v v v +

4 4 8 8 8 8 8 +
     k   c
+ + + + + + + +
         r   R
+ + + + + + + +
   r         E
+ + + + + + + +
""",
    roof=False,
)

RAILWAY_HOTEL = draw(
    "Railway hotel",
    """
+-+w+-+->->-+-+
|x   x|  U U  |
+     +       +
w     (       <
+-+-+-+       +
|n n n        |
+             +
w    d       dw
+w+<+w+w+-+<+w+

+i+i+ +i+i+ +i+
""",
    """
+-+w+-+-+-+-+-+
|u   x|  : :  |
+     +       +
w     (       w
+-+-+-+-+(+-+-+
|u    |      u|
+     +       +
w     |d      w
+-+(+-+-+(+-+-+
i             i
+i+i+i+i+i+i+i+
""",
    roof=True,
    steep=True,
)

THEME = Theme(
    main=(
        RAILWAY_HOTEL,
        HOMESTEAD,
        SHEARING_SHED,
        SHEARERS_QUARTERS,
        MACHINERY_SHED,
        AIRSTRIP_HANGAR,
        CATTLE_YARD,
    ),
    others=(
        RAILWAY_HOTEL,
        SHEARING_SHED,
        MACHINERY_SHED,
        SHEARERS_QUARTERS,
        MEAT_HOUSE,
        AIRSTRIP_HANGAR,
        CATTLE_YARD,
        FUEL_STORE,
        WIND_PUMP,
        DRY_CREEK_BED,
        QUARRY_EDGE,
        ROUND_YARD,
        UTE_GRAVEYARD,
    ),
    where="in the outback",
    by_creek="by the creek",
    in_woods="among the gum trees",
    ground=DIRT,
    road=TRACK,
    path=TRACK,
    clutter="bbbbll55kt",
    more_places=(3, 5),
    spacing=(1, 3),
    woods=(0, 1),
    trees="ttt5bl",
    water=20,
)
