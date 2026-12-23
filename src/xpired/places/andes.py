"""The Andes: farm terraces, adobe yards, corrals and the middle of a mountain village."""

from xpired.drawing import COBBLES, DIRT, GRASS
from xpired.places.place import draw
from xpired.places.theme import Theme

ADOBE_HOMESTEAD = draw(
    "Adobe homestead",
    """
+#+w+#+#+#+#+w+#+#+
#u   d  #  ? 0#x  #
+       +     +   +
w       #     #   w
+#+#+#+(+#+(+#+   +
#h  #. . . . .#   #
+   .         +   +
w   #E . . . .(  u#
+       .     +   +
#   (. . ? . .#d  w
+   +         +#+(+
(   #. . . . . L .s
+   +       .     +
#h  w. . . . 0 . .s
+#+#+s+s+ +s+s+s+s+
""",
    roof=True,
)

VILLAGE_CHURCH = draw(
    "Village church",
    """
    +#+#+#+#+#+
 . .#  a  #   #
    +     +   +
 . .w         w
    +     +#+(+
 . .#p   p#. .
    +     +
 . .wp   pw. .
    +     +
 . .#p   p#. .
+s+ +#+)+#.s+s+
s. . . . . I .s
+     .       +
s. . . ! . . .s
+             +
 . . . . . . .s
.           . +
s8 . . . . . 8s
+s+s+s+ +s+s+s+
""",
    roof=True,
    steep=True,
)

WEAVING_WORKSHOP = draw(
    "Weaving workshop",
    """
+#+w+#+#+w+#+#+#+
#x   x     d   x#
+               +
w  d            w
+     +#+ +w+ +#+
#     #. . . . L
+     +
w      . . . . .
+     + +{+{+{+ +
#x   d#. . . . .
+#+ +#+ + . . + +
 . . . . . & 0 .
+ +{+{+{+ + + + +
s. . . . . . . .s
+s+s+ +s+s+s+ +s+
""",
    roof=True,
)

STONE_STOREHOUSE = draw(
    "Stone storehouse",
    """
+-+w+-+-+w+-+-+w+-+
|0   0|P   P|x   0|
+     +     +     +
|           |     (
+-+(+-+-+(+-+-+(+-+
 . . . . . . . . .
+s+s+s+ +s+s.s+s+s+
 . . . . . . k . .
+s+s+s+s+s+s+ +s+s+
""",
    roof=True,
    steep=True,
)

HERDER_HUT = draw(
    "Herder hut",
    """
+-+-+-+ +s+s+ +
|u   ?|.s. .s.
+     +s+ . +s+
w      . . h .s
+-+ +-+       +
 . . .s. . . .s
+ . + +s+     +
 . E . .s. . .s
+ + + + +s+ +s+
""",
    roof=True,
    steep=True,
)

GRAIN_MILL = draw(
    "Grain mill",
    """
+ + + + + + +
 . .s~s. . .
  +-+-+w+-+
 .|0     P|.
  +       +
 .   q    w.
  +       +
 .|        .
  +w+-+-+-+
 . .s~s. . .
+ + + + + + +
 . .s~s. . .
+ + + + + + +
""",
    roof=True,
    steep=True,
)

TERRACED_SLOPE = draw(
    "Terraced slope",
    """
+ + + + + + + + + +
      s   s   s   s
+ + +s+ + + + + + +
    s         s  k
+s+s+ + +s+ + + + +
        s         s
+ + + +s+ + + + + +
      s    b  s   s
+s+ +s+ + + +s+ + +
            s     s
+ + + + +s+s+ + +s+
 k      s       s
+s+s+ +s+ + + +s+ +
     r        s
+ + + + + +s+s+ + +
          s      t
+s+ +s+s+s+ + + + +
""",
    roof=False,
)

POTATO_TERRACE = draw(
    "Potato terrace",
    """
+ +s+s+s+s+ +s+s+ +
  s
+ +             + +
  s  b b   b b bs
+s+s+ +s+s+s+s+s+ +
              s
+             + + +
s  b b b   b  s
+s+s+s+s+ +s+s+ + +
""",
    roof=False,
)

LLAMA_CORRAL = draw(
    "Llama corral",
    """
+ +s+s+s+s+ + + + +
  s       s
+s+       +s+s+s+ +
s           s   s
+           +   +s+
s      o          s
+           +     +
            s    hs
+           +   +s+
s    h      s
+s+       +s+s+s+ +
  s       s
+ +s+s+ +s+ + + + +
""",
    roof=False,
)

VILLAGE_SQUARE = draw(
    "Village square",
    """
+ +{+{+ +{+{+ + + +
 t 3 3   3 3     t
+ + + + + + + + + +

+ + +s+s+ +s+s+ + +
{3  sD       Ds  3{
+ + +         + + +
{3  s    j    s
+ + +         + + +
       j F j
+ + +         + + +
    s    j    s  3{
+ + +         + + +
{3  sD       Ds  3{
+ + +s+s+ +s+s+ + +

+ + + + + + + + + +
 t     3 3   D D t
+ + + +{+{+ + + + +
""",
    roof=False,
    yard=COBBLES,
)

IRRIGATION_CHANNEL = draw(
    "Irrigation channel",
    """
+s+s+ +s+s+s+ +s+s+
 ~ ~   ~ ~ ~   ~ ~
+ + + + + + + + + +
 b   b  s~s  b   b
+ + + + + + + + + +
        s~s
+s+s+s+ + + +s+s+s+

+ + + + + + + + + +
   b   bs~s    b
+s+ +s+s+ +s+s+ +s+
""",
    roof=False,
)

HALF_BUILT_HOUSE = draw(
    "Half-built house",
    """
+#+#+s+s+#+ + +
#         #  P
+         + + +
#  [      s  P
+#+#+ +#+s+ + +
s            ~
+         + + +
#         #~ ~
+#+s+ +s+#+ + +
 P P   P P   h
+ + + + + + + +
""",
    roof=False,
)

THEME = Theme(
    main=(
        ADOBE_HOMESTEAD,
        VILLAGE_CHURCH,
        WEAVING_WORKSHOP,
        STONE_STOREHOUSE,
        TERRACED_SLOPE,
        LLAMA_CORRAL,
        VILLAGE_SQUARE,
    ),
    others=(
        ADOBE_HOMESTEAD,
        HERDER_HUT,
        GRAIN_MILL,
        TERRACED_SLOPE,
        TERRACED_SLOPE,
        POTATO_TERRACE,
        POTATO_TERRACE,
        LLAMA_CORRAL,
        IRRIGATION_CHANNEL,
        HALF_BUILT_HOUSE,
    ),
    where="high in the Andes",
    by_stream="by the mountain stream",
    by_creek="by the irrigation ditch",
    in_woods="among the eucalyptus trees",
    ground=GRASS,
    road=DIRT,
    path=COBBLES,
    clutter="kkkttbbl",
    more_places=(4, 6),
    fields=(9, 12),
    woods=(0, 2),
    water=50,
    trees="ttttbk",
    crops="bbbbkh",
    borders="sssm",
)
