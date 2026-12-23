"""A public housing estate in Singapore: open ground floors, food stalls and shaded walkways."""

from xpired.drawing import GRASS, PAVEMENT, STREET
from xpired.places.place import draw
from xpired.places.theme import Theme

VOID_DECK = draw(
    "Void deck",
    """
.     +-+w+-+ .
 Z . L|x    |. 9 .
+ + + +   ^ + + + +
     K|    U
+ + + +-+ ^ + + + +
 I     I   U I
+ + + + + + + + + +
   d         j
+ + + + + + + + +g+
     d   d    g  n|
+ + + + + + + +   +
 I     I     I|  x|
+ + + + + + + + +-+
""",
    """
+ + + +-+w+-+ + + +
 . . .|     |. . .
+-+w+-v     +-+w+-+
|u   x|U   :|n   u|
+     v     +     +
w     |U   :|     w
+     +     +     +
|     (     (     |
+-+-+-+-+(+-+-+-+-+
|u    (     (    u|
+     +     +     +
wd    |Q   n|    dw
+-+w+-+-+w+-+-+w+-+
""",
    """
+ + + +-+w+-+ + + +
 . . .|    j|. . .
+-+w+-+     +-+w+-+
|x   u|:    |u   d|
+     +     +     +
w     |:    |     w
+     +     +     +
|     (     (     |
+-+-+-+-+(+-+-+-+-+
|n    (     (    x|
+     +     +     +
wu    |d   Q|    uw
+-+w+-+-+w+-+-+w+-+
""",
    roof=True,
)

HAWKER_CENTER = draw(
    "Hawker center",
    """
  +-+w+-+ +w+-+-+w+
 .|?  |   |   |q  |
  +w+ +w+ + +w+w+ +
 .
  + + + + + + + + +
 .i  d   d   I d  i
  + + + + + + + + +
 .
  + + + + + + + + +
 .i  d I d     d  i
  + + + + + + + + +
 .
  + + + + +w+ + +w+
 . Z     I|   |  ?|
  + + + + +w+-+ +-+
""",
    roof=True,
    steep=True,
)

SHOPHOUSE_ROW = draw(
    "Shophouse row",
    """
  +-+(+w+-+(+-+
 .|x  |  q|   |
  +   +   +   +
 .|   |       w
  +-+ + +-+-+ +
 .|.  |  .|.  |
  +   + +w+w+ +
 .|      x|   |
  +   +   +   +
 L|n  |n  |  d|
  +   +   +   +
 .w   |   |
  +g+<+<+g+ + +
 .
  + + + + + + +
 . I   I   I
  + + + + + + +
""",
    roof=True,
)

COVERED_WALKWAY = draw(
    "Covered walkway",
    """
+ +i+i+ + .
 I j   I . Z .
+ + + + +
        i. . .
+ + + + + + + +
 . .
.   + + + + + +
 t . I K K   I
    + +i+i+ + +
""",
    roof=True,
    steep=True,
)

WET_MARKET = draw(
    "Wet market",
    """
  +s+s+ +s+s+
 .s         s
  + + + + + +
 .s  n   n  s
  + + + + + +
 .s  3   I  s
  + + + + + +
 .          s
  + + + + + +
 .s  I   3  s
  + + + + + +
 .s  o   n  s
  + + + + + +
 .s
  +-+ + + + +
 .|c  |  P  s
  +   + + + +
 .|   |    Bs
  + +-+ +s+s+
""",
    roof=True,
    steep=True,
)

PARKING_DECK = draw(
    "Parking deck",
    """
  +s+s+s+s+s+ +-+
 .sv   v I  |   |
  + + + + + +   +
 .s         |   w
  + + + + + +-+ +
 .s
  + + + + + + + +
 Ls  I v   v I  s
  + + + + + + + +
 .s  V   v v    s
  + + + + + + + +
 .              s
  + + + + + + + +
 .sv v   I v   vs
  +s+s+ +s+s+s+s+
""",
    roof=True,
)

COURTYARD_TEMPLE = draw(
    "Courtyard temple",
    """
  +-+-+w+-+w+-+-+
 .|  d   a   d  |
  +             +
 .     I   I    |
  +   +     +   +
 .|   i. . .i   w
  +   + .   +   +
 .w    . 0 .    |
  +   +     +   +
 .|x     d
  +-+w+-+ +-+w+-+
 . I   M   M   I
  + + + + + + + +
""",
    roof=True,
    steep=True,
)

DRAGON_PLAYGROUND = draw(
    "Dragon playground",
    """
+s+s+s+ +s+s+s+
s            ts
+ + + + + + + +
s  M   Y Y Y  s
+ + + + + + + +
   Y   Y   Y  s
+ + + + + + + +
s  Y Y Y   Y Ys
+ + + + + + + +
sj     j      s
+s+s+s+s+s+ +s+
""",
    roof=False,
)

PLANTER_GARDEN = draw(
    "Planter garden",
    """
+f+f+f+f+ +
f7   Z Z  f
+    : :  +
f         f
+         +
fZ Z   J
+         +
          f
+    : :  +
fx   Z Z 0f
+f+ +f+f+f+
""",
    roof=False,
)

STORM_CANAL = draw(
    "Storm canal",
    """
+ + + + + + + +
           t
+i+ +i+i+ + + +
s~i i~ ~i
+ + + + +i+ +i+
s~i i~ ~ ~i i~s
+i+ +i+ + + + +
      i~ ~i i~s
+ + + +i+i+ +i+
   j
+ + + + + + + +
""",
    roof=False,
)

CHESS_CORNER = draw(
    "Chess corner",
    """
+ +:+:+ +
 I     I
+       +
   d j
+       +
:    d  :
+       +
 I     I
+ +:+:+ +
""",
    roof=False,
)

OPERA_STAGE = draw(
    "Opera stage",
    """
+ + + + + + +
  {  c d  {
+ + +y+y+ + +
  {       {G
+ +       + +
 t{B
+ +f+f+f+ + +
   j j   j t
+ + + + + + +
 j     a   j
+ + + + + + +
""",
    roof=False,
)

THEME = Theme(
    main=(
        VOID_DECK,
        HAWKER_CENTER,
        SHOPHOUSE_ROW,
        WET_MARKET,
        PARKING_DECK,
        COURTYARD_TEMPLE,
    ),
    others=(
        VOID_DECK,
        SHOPHOUSE_ROW,
        COVERED_WALKWAY,
        COURTYARD_TEMPLE,
        DRAGON_PLAYGROUND,
        PLANTER_GARDEN,
        STORM_CANAL,
        CHESS_CORNER,
        OPERA_STAGE,
    ),
    where="in the heartland",
    by_stream="by the canal",
    by_creek="by the storm drain",
    in_woods="under the rain trees",
    ground=GRASS,
    road=STREET,
    path=PAVEMENT,
    clutter="ttttJJZZDbbj",
    streets=True,
    parked="vvV9=",
    more_places=(5, 8),
    woods=(0, 2),
    trees="tttJb",
    water=100,
)
