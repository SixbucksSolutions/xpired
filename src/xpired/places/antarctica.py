"""A research station in Antarctica: its buildings, a field camp and what is stored in the snow."""

from xpired.drawing import DECK, DEEP_SNOW, SNOW, TRACK
from xpired.places.place import draw
from xpired.places.theme import Theme

WINTERING_QUARTERS = draw(
    "Wintering quarters",
    """
+-+w+-+w+-+w+-+w+-+
|u  yu  yu  yu   x|
+y+(+y+(+y+(+y+ + +
}                 |
+-.-+w+-+ +-+w+-+-+
 . ^ . .| |. . . L
+-+w+-+-+ +-+-+w+-+
|x   d            }
+         +y+(+y+(+
w        dy   y   w
+         +   +   +
|  Q Q   dy  uy  u|
+-+w+-+w+-+-+w+-+-+
""",
    roof=True,
)

STATION_GALLEY = draw(
    "Station galley",
    """
+-+w+-+w+-+w+-+w+-+
|  d j   d   j d  w
+                 +
|                 }
+                 +
wQ   j d     d j  |
+-+(+w+-+w+-+-+ +-+
|?    |. . .|d   Q|
+     +     +     +
w? n  }. . .w     w
+     .     +     +
|c x  |^ . L|x   Q|
+-+w+-+     +-+w+-+
""",
    roof=True,
)

ICE_LABORATORY = draw(
    "Ice laboratory",
    """
+-+w+-+w+
|n  y  x|. . . .
+       +
w   y   w. . L .
+       + +-+w+-+
|n d   n|.|x   x|
+ +y+<+y+-+     +
}               |
+y+ + +y+-+     +
|   y  d|.|q   c|
+       + +-+}+-+
w   y   |. . . .
+       +     .
|x  yn n|. . . ^
+-+w+-+w+
""",
    roof=True,
)

DIESEL_POWER_HOUSE = draw(
    "Diesel power house",
    """
+-+w+-+-+w+-+-+ + +
|@   @y    n n|. .
+     +       . .
w     w       |% o
+     +       + .
|@   @   G.G  |. o
+     +       +
|             }. .
+     +       +
|q   By  G.G  w. .
+     +       +
|    By       |L .
+-+}+-+-+w+-+w+
""",
    roof=True,
)

SNOW_VEHICLE_SHED = draw(
    "Snow vehicle shed",
    """
  +-+w+-+-+-+w+-+
 .|n n    y    x|
  +       +     +
 .|       w     |
  +       +y+(+y+
 .}             }
  +             +
 .|    T     T  |
  +    .     .  +
 .|q   T     T B|
  +-+ + +-+ + +-+
 . . . . . . . .
  .     .   .
 . ^ . . 2 . 2 .
  + + + + + + + +
""",
    roof=True,
    steep=True,
)

STATION_HUB = draw(
    "Station hub",
    """
      + +
 . . .| |. . . . .
  .   + +     .
 . ^ .| |. . . ^ .
      +}+-+-+-+w+-+
 . . .|     }
      +     +-+-+-+
 . . .w  x  |L . .
+-+w+-+     +
      }     w. . .
+-+-+-+-+-+}+
 . . . . .| |. . .
    .     + + .
 . . ^ . .| |. ^ .
          + +
""",
    roof=True,
)

PLANT_CONTAINER = draw(
    "Plant container",
    """
  +w+w+w+w+w+-+
 .wD D   D D  |
  +           +
 L|
  +           +
 .wD D D   D x|
  .w+w+w+ +-.w+
 . ^ . .|  . B
        +-+
""",
    roof=True,
)

ICE_CORE_TRENCH = draw(
    "Ice core trench",
    """
+ + + + + + + + + +
   ^ ^   ^ ^ ^   G
- - - - - - - - - +
 x x  {    x{  x
< - - - - - - - - +
         [
- - v - - - - - > +
   n  {d    {  n
+ + + + + + + + + +
""",
    roof=False,
)

FIELD_CAMP = draw(
    "Field camp",
    """
+m+m+m+ +m+m+m+m+ +

+{+{+ +{+{+ +{+{+{+
{u  { {  u{ {?    {
+   + +   + +     +
{     {     {d d
+{+ + +{+ + +{+ +{+

+ + + + + + + + + +
 2   2 R     P c
+ + + + + + + + + +
""",
    roof=False,
)

DRUM_DEPOT = draw(
    "Drum depot",
    """
+m+m+m+m+ +m+m+m+
mB B B B   B B Bm
+               +
                m
+               +
mB B   B B B B
+               +
m  o o     $    m
+m+m+m+ +m+m+m+m+
""",
    roof=False,
)

CARGO_LINE = draw(
    "Cargo line",
    """
+ + + + + + + + + +
 C.C   c P c   C.C
+ + + + + + + + + +

+ + + + + + + + + +
 ^   ^ ^     R 2
+ + + + + + + + + +
""",
    roof=False,
)

ANTENNA_FIELD = draw(
    "Antenna field",
    """
+ + + + + + + +
 B     4     B
+ +:+ + + +:+ +
    :     :
+ + +:+ +:+ + +
      : :
+ + + + + + + +
 c     4     G
+ + + + + + + +
      : :
+ + +:+ +:+ + +
    :     :
+ +:+ + + +:+ +
 B     4     B
+ + + + + + + +
""",
    roof=False,
    yard=DEEP_SNOW,
)

POLAR_DORMITORY = draw(
    "Polar dormitory",
    """
  +-+w+-+w+-+w+-+
 .|x   d|d   n ?|
  +     +       +
 L}     (       w
  +     +-+-+(+-+
 .|  Q          }
  + > >         +
 .|  U U   j   j|
  +-+-+-+w+-+w+-+
""",
    """
  +-+w+-+w+-+w+-+
 .|u   u|u     u|
  +     +       +
 .|     |       w
  +-+(+-+-+(+-+-+
 .|             w
  +             +
 .|  : :   x   x|
  +-+-+-+w+-+w+-+
""",
    roof=True,
)

THEME = Theme(
    main=(
        POLAR_DORMITORY,
        WINTERING_QUARTERS,
        STATION_GALLEY,
        ICE_LABORATORY,
        DIESEL_POWER_HOUSE,
        SNOW_VEHICLE_SHED,
        STATION_HUB,
        ICE_CORE_TRENCH,
        FIELD_CAMP,
    ),
    others=(
        POLAR_DORMITORY,
        WINTERING_QUARTERS,
        ICE_LABORATORY,
        STATION_HUB,
        PLANT_CONTAINER,
        ICE_CORE_TRENCH,
        FIELD_CAMP,
        DRUM_DEPOT,
        CARGO_LINE,
        ANTENNA_FIELD,
    ),
    where="on the ice shelf",
    in_woods="in the snowdrifts",
    ground=SNOW,
    road=TRACK,
    path=DECK,
    clutter="^^^^^^^^BPR2",
    more_places=(2, 4),
    spacing=(2, 3),
    woods=(0, 2),
    trees="^",
)
