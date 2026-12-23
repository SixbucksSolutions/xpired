"""The East African savanna: a ranger station, a trading village and what lies on the plain."""

from xpired.drawing import DIRT, GRASS, TRACK
from xpired.places.place import draw
from xpired.places.theme import Theme

RANGER_STATION = draw(
    "Ranger station",
    """
+-+w+-+w+-+w+-+ + +
|x   x|n   d  w. .
+     +       + . +
w            n|. 4
+-+(+-+-+(+w+-+ + +
 I     I     I . .
+-+w+-+ + + + + + +
|u   u|. . . . . .
+     + + + + . + +
w     (. . . . v .
+     + + + + + . +
|u   u|L . . . . o
+-+w+-+s+s+ +s+s+s+
""",
    roof=True,
    yard=DIRT,
)

CLASSROOM_BLOCK = draw(
    "Classroom block",
    """
+-+w+w+-+-+w+w+-+ +
|  d d  |  d d  |.
+       +       + +
w               w.
+       +       + +
|  d d n|n d d  |.
+w+ +-+w+w+-+ +w+ +
 I     I       I .
+ + +s+s+s+s+ + + +
 . . . . . . . . .
. + + + . + + + . +
 o . . . t . . . j
+ + + + + + + + + +
""",
    roof=True,
    steep=True,
    yard=DIRT,
)

DUKA_ROW = draw(
    "Duka row",
    """
+ +-+-+w+-+-+ + + +
|  x|x   x|x  |L .
+   +     +   + . +
|n  |n    |  n|. E
+w+ +w+ +w+ +w+ + +
     j       0 . .
+ + + + + + + + . +
 I   I   I   I . K
+ + + + + + + + + +
 . . . . . . . . .
+ . + + + . + + + +
 . 3 . . . 9 . . .
+ + + + + + + + + +
""",
    roof=True,
    yard=DIRT,
)

DISPENSARY = draw(
    "Dispensary",
    """
+-+w+-+w+-+w+-+-+ +
|u   u|     |x  |L
+     +     +   + +
w     (  d   n  w.
+-+ +w+ +-+w+ +-+ +
|  d|  j j  |x n|.
+   +       +   + +
w    j     j    (.
+   +       +   + +
|u  |I     I|   w.
+w+-+ + + + +-+w+ +
""",
    roof=True,
    yard=DIRT,
)

AIRSTRIP = draw(
    "Airstrip",
    """
+y+w+y+y+ + + + + +
yc     xy. . . . .
+       + . . + + +
w  n     . B B . .
+y+w+ +y+ + . + . +
 I j   I L . B . v
+ + + + + + + + + +
 . . . . . . . . .
+ + + + + . + + + +
 . . . . . R . . .
+ + + + + + + + + +
 . . . . . . . . .
. + + . + . + + . +
 k . . k . k . . k
+ + + + + + + + + +
""",
    roof=True,
    yard=DIRT,
)

TRUCK_WORKSHOP = draw(
    "Truck workshop",
    """
+-+w+-+-+w+-+w+-+ +
|n n   q B|x   x|L
+         +     + +
|  V   v  |    dw.
+  .      + +-+w+ +
   V             .
+                 +
 I   I   I     I .
+ + + + + + + + + +
 . . . . . . . . .
+ + . . + + . + + +
 . . X X . . B . .
+f+f+f+ + +f+f+f+f+
""",
    roof=True,
    yard=DIRT,
)

RESEARCH_CAMP = draw(
    "Research camp",
    """
+{+{+ + +{+{+{+ + +
{u      {  x  {  4
+{+{+ + +     + + +
           d  {  G
+ + + + +{+{+ + + +

+{+{+ + + + + + + +
{u     j &       o
+{+{+ + + + + + + +
         j     V
+ + + + + + + +.+ +
    { {   { {  V
+ + + + + + + + + +
    {u{   {u{
+ + +{+ + +{+ + + +
""",
    roof=False,
    yard=DIRT,
)

CATTLE_BOMA = draw(
    "Cattle boma",
    """
    +#+#+ +#+#+
    #u  # #  u#
  +e+#+ + + +#+e+
  e             e
+e+             +e+
e        0        e
+#+   +e+e+ +   +#+
# #   e     e   # #
+ +   +     +   + +
#     e  h  e     #
+#+   +     +   +#+
e     e     e     e
+     + +e+e+     +
e  E              e
+e+             +e+
  e          R  e
  +e+         +e+
    e         e
    +e+ +e+e+e+
""",
    roof=False,
    yard=DIRT,
)

WATERHOLE = draw(
    "Waterhole",
    """
+ + + + + + + + + +
     k         t
+ + +m+m+ + + + + +
     ~ ~ ~     5
+ + + + + + + + + +
 k ~ ~ ~ ~   ~ ~
+ + + + + + + + + +
   ~ ~ ~     ~ ~ k
+ + + + + + + + + +
     ~ k   ~ ~ ~
+ + +m+ + + + + + +
   l       ~ ~
+ + + + + +m+m+ + +
 t               k
+ + + + + + + + + +
""",
    roof=False,
    yard=DIRT,
)

KOPJE = draw(
    "Kopje",
    """
+ + + + + + + + + +
     k     k
+ + + + + + + + + +
   k ! !   ! ! k
+ + + + + + + + + +
   ! ! t     ! !
+ + + + + + + + + +
 k       k     ! b
+ + + + + + + + + +
   ! !       t
+ + + + + + + + + +
 k ! ! !   ! !   k
+ + + + + + + + + +
     k !   ! k
+ + + + + + + + + +
   b           k
+ + + + + + + + + +
""",
    roof=False,
)

BOREHOLE = draw(
    "Borehole",
    """
+f+f+f+ +f+f+
f  o     G  f
+           +
f    W % % %
+           +
f          of
+f+ +f+f+f+f+
     0 0   k
+ + + + + + +
""",
    roof=False,
    yard=DIRT,
)

WEEKLY_MARKET = draw(
    "Weekly market",
    """
+ + + + + + + +
   3 3   3 3
+ + + + + + + +
 R           9
+ + + + + + + +
 3   0 t j   3
+ + + + + + + +
 3     j
+ + + + + + + +
   P 3   3 3
+ + + + + + + +
""",
    roof=False,
    yard=DIRT,
)

SAFARI_LODGE = draw(
    "Safari lodge",
    """
+y+w+y+w+y+w+y+
y      I     xy
+             +
w  Q   d   Q  (
+             +
y             y
+     < <     +
y      U U    y
+y+w+y+y+y+(+w+
""",
    """
+y+w+y+w+y+w+y+
y             y
+     +i+i+   +
wu    i: :i   w
+y+(+y+ + +(+y+
y     y: :y   y
+     + + +   +
wu     : :y  uw
+y+w+y+y+y+w+y+
""",
    roof=True,
    steep=True,
)

THEME = Theme(
    main=(
        SAFARI_LODGE,
        RANGER_STATION,
        CLASSROOM_BLOCK,
        DUKA_ROW,
        DISPENSARY,
        TRUCK_WORKSHOP,
        RESEARCH_CAMP,
        CATTLE_BOMA,
        KOPJE,
        WATERHOLE,
        AIRSTRIP,
    ),
    others=(
        SAFARI_LODGE,
        DUKA_ROW,
        DISPENSARY,
        AIRSTRIP,
        RESEARCH_CAMP,
        CATTLE_BOMA,
        WATERHOLE,
        KOPJE,
        BOREHOLE,
        WEEKLY_MARKET,
    ),
    where="on the plain",
    by_creek="by the creek",
    in_woods="among the acacias",
    ground=GRASS,
    road=TRACK,
    path=TRACK,
    clutter="bbbkklt5",
    more_places=(2, 3),
    fields=(0, 1),
    woods=(1, 4),
    water=35,
    spacing=(2, 2),
    trees="ttkb5",
    crops="bbl",
    borders="eef",
)
