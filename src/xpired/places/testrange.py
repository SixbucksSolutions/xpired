"""A forbidden test range on a dry lake: hangars, a cold laboratory and things built to be hit."""

from xpired.drawing import DIRT, PAVEMENT, SAND, STREET
from xpired.places.place import draw
from xpired.places.theme import Theme

COLD_LABORATORY = draw(
    "Cold laboratory",
    """
+-+-+-+-+-+-+w+}+-+
|x x   x I n n   x|
+                 +
}            d    w
+                 +
|x x   x I   d    |
+                 +
|I I   I I       n|
+         +g+g+<+g+
w           <     }
+-+-+-+ +-+-+-.-+w+
 . L|   |  x|. G .
+ + + +-+ +-+ + . +
 . .|   (  d|. . o
+ + +-+w+}+w+ + + +
""",
    roof=True,
)

COVERED_HANGAR = draw(
    "Covered hangar",
    """
  +-+-+w+-+w+-+ +-+
 .|n n   q        |
  +               +
 .|               w
  +   +{+{+{+ +   +
 .    {X.X    {
  +   +       +   +
 .    {    X.X{  G|
  +   + +{+{+{+   +
 .|               |
  +               +
 .w  B         R  w
  +               +
 .|P             c|
  +-+ + + + + + +-+
""",
    roof=True,
    steep=True,
    yard=PAVEMENT,
)

WRECKAGE_HANGAR = draw(
    "Wreckage hangar",
    """
+-+-+ + + + +-+-+ +
|d             d|.
+               + +
|      X r      |.
+               + +
w    r     X     .
+               + +
|  X   r     r  |.
+               + +
|r       r     Xw.
+               + +
       d         .
+               + +
|d c         P d|.
+-+-+ + + + +-+-+ +
""",
    roof=True,
    steep=True,
    yard=PAVEMENT,
)

CONTROL_BUNKER = draw(
    "Control bunker",
    """
+m+m+m+m+m+m+ +
m. . . . . . .
+ +-+-+-+-+-+ +
m.|I   q q I|.m
+ +         + +
 .}         }.m
+ +         + +
m.w  n   n  |Lm
+ +         + +
m.w         w.m
+ +         + +
m.|I n   n I|.m
+ +-+w+w+w+-+ +
 . . . . . . .m
+ +m+m+m+m+m+m+
""",
    roof=True,
)

RADAR_STATION = draw(
    "Radar station",
    """
.f.f.f+-+w+-+
f4 . .|q   q|
. . . +     +
f. O .}     w
. . . +     +
f. . L|n   n|
+-+w+-+     +
|d   x|     }
+     +     +
w           |
+-+}+-+-+w+-+
""",
    roof=True,
)

DECONTAMINATION_BLOCK = draw(
    "Decontamination block",
    """
+ + + + +-+
 L .|    %|
+-+}+     +
|x  |     w
+{+ +     +
w      V  |
+}+{+     +
|  o|     |
+ +{+     +
|   |    P|
+{+ +     +
wn        |
+-+}+-+ + +
""",
    roof=True,
)

DESERT_BARRACKS = draw(
    "Desert barracks",
    """
+y+w+y+w+y+w+y+w+
yu   u   u  yo  y
+           +   +
(           (   (
+           +y+y+
w           w. .
+           . + +
yu   u   x  yj .
+y+(+y+w+y+(+ + +
""",
    roof=True,
    steep=True,
)

RANGE_GATE = draw(
    "Range gate",
    """
+*+*+*+ + +*+*+
*             *
+-+w+ +s+ + + +
|n  w         *
+   +         +
w          I  *
+w+-+ + +s+s+ +
*      v      *
+ + + +s+ + + +
*  B         B*
+*+*+ + +*+*+*+
""",
    roof=False,
    yard=PAVEMENT,
)

ENGINE_TEST_STAND = draw(
    "Engine test stand",
    """
+ + + + + + + + +
 O   O       G P
+ + + + + + + + +
 % % %
+ + + + + + + + +
     % I [   I
+ + + + + + + + +
       [ q.q [ G
+ + + + + + + + +
       I     I
+s+s+ + + + + + +
 d n    m   m
+ + + +m+ + +m+ +
      m  r    mk
+ + + + + + + + +
""",
    roof=False,
    yard=PAVEMENT,
)

TARGET_ROW = draw(
    "Target row",
    """
+y+w+y+ +-+-+ +y+ +
y  d  y |r  |  r  y
+     + +   +     +
w        d  w    r
+   +y+ +   +     +
y  Qy   |        r
+y+ + + +-+ + +w+y+
 v     4   r     v
+ + + + + + + + + +
""",
    roof=False,
    yard=DIRT,
)

RUNWAY_EDGE = draw(
    "Runway edge",
    """
+ + + + + + + + + +
 $     G   R R   o
+ + + + + + + + + +
   c
+s+s+ +s+s+ +s+s+ +
     B       V
+ + + + + + + + + +
 P               P
+ + + + + + + + + +
""",
    roof=False,
    yard=STREET,
)

CRASH_SCAR = draw(
    "Crash scar",
    """
+ + - - ^ - -{+ +
       r     X{
- - - - - - -.-{+
 r       r   X  {
< - - - - - -.- +
     r     X.X  {
+ + + - - - - - +
 B         r    {
+ + + + + + + +{+
""",
    roof=False,
    yard=DIRT,
)

CONTROL_TOWER = draw(
    "Control tower",
    """
  +-+->->-+-+
 .|x   U U  |
  +         +
 L}         w
  +         +
 .|G   n    |
  +         +
 .|q       B|
  +-+w+-+(+-+
""",
    """
  +-+w+-+-+-+
 .|d   : :  |
  +         +
 .w    d    w
  +         +
 .|x        |
  +   < <   +
 .|    U U  |
  +-+w+-+-+-+
""",
    """
  +w+w+w+w+w+
 .w  n n n  w
  +         +
 .w         w
  +         +
 .w         w
  +         +
 .w    : :  w
  +w+w+w+w+w+
""",
    roof=True,
)

THEME = Theme(
    main=(
        CONTROL_TOWER,
        COLD_LABORATORY,
        COVERED_HANGAR,
        WRECKAGE_HANGAR,
        CONTROL_BUNKER,
        ENGINE_TEST_STAND,
    ),
    others=(
        CONTROL_TOWER,
        CONTROL_BUNKER,
        RADAR_STATION,
        DECONTAMINATION_BLOCK,
        DESERT_BARRACKS,
        RANGE_GATE,
        ENGINE_TEST_STAND,
        TARGET_ROW,
        RUNWAY_EDGE,
        CRASH_SCAR,
    ),
    where="on the dry lake",
    ground=SAND,
    road=STREET,
    path=PAVEMENT,
    clutter="BBcPGkbbr",
    streets=True,
    parked="VvcG",
    more_places=(2, 4),
    woods=(0, 2),
    trees="rrrkX",
    in_woods="in the debris field",
)
