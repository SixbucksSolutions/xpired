"""Old lanes in a northern Chinese city: courtyard houses behind gray walls, and what is between."""

from xpired.drawing import COBBLES, DIRT, GRASS, PAVEMENT
from xpired.places.place import draw
from xpired.places.theme import Theme

COURTYARD_HOUSE = draw(
    "Courtyard house",
    """
+(+-+-+-+-+-+-+-+
|   |x   d  |  u|
+   +       +   +
|u             x|
+-+ +w+(+/+w+-+-+
|u  /. . . .w  n|
+   + .   . +   +
|   (. t . 0/   |
+   +       +   +
|n  w. . . .(   (
+   + .     +-.-+
|x  |. Z . . . 0|
+ +-+-+w+(+/+(+-+
|    d      |  K|
+           +   +
|x       j  |   |
+-+-+-+-+-+-+(+-+
""",
    roof=True,
    steep=True,
    yard=COBBLES,
)

TWO_COURT_HOUSE = draw(
    "Two-court house",
    """
+-+-+-+-+(+-+-+
|x  |  a  |  u|
+   +     +   +
wu            w
+-+ ./+(+/+ +-+
|   w0 . .w  d|
+   +   . +   +
|n  (. . t/   (
+   +     +   +
|x  |. . .(   |
+ +-+-+ +-+-.-+
| i. . . . . 0|
+ + + .     +-+
(  . . Z . . .|
+ +-+w+ +/+w+(+
|x   d      | |
+           + +
|u       n  | |
+-+w+(+w+-+-+(+
""",
    roof=True,
    steep=True,
    yard=COBBLES,
)

TEA_YARD = draw(
    "Tea yard",
    """
+-+-+-+-+-+-+s.s+s+
|? 0|x      w. d .s
+   +       +     +
|    n n     . . .s
+-+ +       + .   +
w    d     d/. t .s
+           +     +
       I     . . .
+           + .   +
w  d     d  |. d .s
+/+w+ + +w+/+     +
iI         I . . .s
+i+i+ + +i+i+s+ +s+
""",
    roof=True,
    steep=True,
    yard=COBBLES,
)

CROWDED_COURTYARD = draw(
    "Crowded courtyard",
    """
+-+-+-+-+-+-+ +
|  u|u   x|   |
+   +     +   +
|  d|    d|x  |
+ +-+w+ ./+ +-+
|   /. . K . L|
+   + .y+y+   +
|u   .y? . . .|
+   + +y+w+y.y+
w  nw. . .y. P|
+   + .       +
|   /. t . . .|
+-+ .y+y+     +
|x  |E . . . .|
+   +y+ .   +-+
|u   . . 0 . .|
+-+-+-+-+-+-+ +
""",
    roof=True,
    yard=DIRT,
)

NOODLE_SHOP = draw(
    "Noodle shop",
    """
+/+<+w+<+/+
|    d    |
+         +
w  d      w
+         +
|? ?     x|
+-+-+(+w.-+
|L . . . 0|
+         +
|. . . . .
.     .   +
|E . . t .|
+-+ +-+-+-+
""",
    roof=True,
    yard=DIRT,
)

BICYCLE_WORKSHOP = draw(
    "Bicycle workshop",
    """
+-+-+w+-+-+-+
|n q    |x x|
+       +   +
w    n      |
. +i+ .i+   +
|R . . K/
+   .   +-+-+
|. . 9 . L .
+ .   . +
|. K . 0|. .
+-+-+ +-+
""",
    roof=True,
    yard=DIRT,
)

LANE_GATE = draw(
    "Lane gate",
    """
+ + + . + . + + + +
 . . . M . M . . .
    +-+-+ +-+-+
 . .|u  / /  n|. .
+-+-+   + +   +-+-+
 . .w         w. .
    .-+w+ +w.-+
 . . K . . . 0 . .
+ + + + + + + + + +
""",
    roof=True,
    steep=True,
)

VINEGAR_YARD = draw(
    "Vinegar yard",
    """
+-+ +-+-+-+
|        o|
+         +
|0 0   0 0|
+         +
|
+         +
|0 0   0 0|
+         +
          |
+         +
|0 0   0 0|
+         +
|x ?     E|
+-+-+-+ +-+
""",
    roof=False,
    yard=DIRT,
)

LAUNDRY_COURT = draw(
    "Laundry court",
    """
+-+-+ +-+-+
|        Z|
+ +{+{+ +{+
   t      |
+{+{+ +{+ +
|      0  |
+ +{+ +{+{+
|  j
+         +
|    d    |
+-+-+-+ +-+
""",
    roof=False,
    yard=DIRT,
)

ROCK_GARDEN = draw(
    "Rock garden",
    """
+-+-+ +-+-+-+-+
|7 7  |       |
+     +       +
|     |  ~ ~ k|
+     +       +
|  D     ~ ~ ~|
+-+ +w+       +
|    k|  ~    w
+     +       +
|  t       k
+     +       +
|    j|7 ~ ~  |
+     +       +
|D    |7   d  |
+-+ +-+-+w+-+-+
""",
    roof=False,
    yard=GRASS,
)

OLD_LOCUST_TREE = draw(
    "Old locust tree",
    """
+-+-+-+ +
|    K K
+       +
|
+ +s+   +
| st   j
+       +
     d
+       +
 0     R
+ + + + +
""",
    roof=False,
    yard=DIRT,
)

BREAKFAST_MARKET = draw(
    "Breakfast market",
    """
+-+-+-+-+ +-+-+-+
|3 3   3     3 3|
+               +

+ +{+{+ +{+ +{+ +
 R 3 3   3 K 9 0
+ + + + + + + + +
""",
    roof=False,
)

TEA_TOWER = draw(
    "Tea tower",
    """
+/+w+-+w+/+
w         w
+         +
/  d   d  /
+         +
|      n  |
+   > >   +
|    U U  |
+-+<+-+-+-+
""",
    """
+w+w+w+w+w+
w  d   d  w
+         +
w         w
+-+/+-+(+-+
|Q        |
+         +
|x   : :  |
+-+w+-+-+w+
""",
    roof=True,
    steep=True,
)

THEME = Theme(
    main=(
        TEA_TOWER,
        COURTYARD_HOUSE,
        TWO_COURT_HOUSE,
        TEA_YARD,
        CROWDED_COURTYARD,
        ROCK_GARDEN,
    ),
    others=(
        TEA_TOWER,
        COURTYARD_HOUSE,
        CROWDED_COURTYARD,
        ROCK_GARDEN,
        NOODLE_SHOP,
        BICYCLE_WORKSHOP,
        LANE_GATE,
        VINEGAR_YARD,
        LAUNDRY_COURT,
        OLD_LOCUST_TREE,
        BREAKFAST_MARKET,
    ),
    where="in the old lanes",
    ground=PAVEMENT,
    road=COBBLES,
    path=COBBLES,
    clutter="ttttKKRPP00j",
    streets=False,
    parked="RRK9v",
    more_places=(5, 7),
    fields=(10, 12),
    borders="--#",
    crops="bbDZ0",
)
