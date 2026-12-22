"""The farm: a house, the buildings around it and what stands in the fields."""

from xpired.drawing import MUD
from xpired.places.place import draw

FARMHOUSE = draw(
    "Farmhouse",
    """
  +-+w+-+-+-+w+-+
 .|     |       |
  +     +       +
 .w     |    d  |
  +     +       +
 .|     (       (
  +     +       +
 L|  d  |       w
  +     +       +
 .|     |       |
  +-+w+-+(+-+-+w+
""",
    roof=True,
)

COTTAGE = draw(
    "Cottage",
    """
  +-+-+w+-+-+
 .|         |
  +         +
 .w      d  (
  +         +
 L|  d      |
  +         +
 .|         w
  +-+(+-+w+-+
""",
    roof=True,
)

BARN = draw(
    "Barn",
    """
  +-+-+-+w+-+-+
 .|h         h|
  +           +
 .
  +           +
 .       T
  +           +
 L|h          |
  +           +
 .|h h       h|
  +-+-+w+-+-+-+
""",
    roof=True,
)

STABLE = draw(
    "Stable",
    """
  +-+w+-+w+-+w+-+
 .|h  f   f    h|
  +   +   +     +
 L|   f   f     |
  +   +   +     +
 .)             )
  +-+(+-+-+(+-+-+
""",
    roof=True,
)

CHAPEL = draw(
    "Chapel",
    """
  +-+w+w+-+
 .|       |
  +       +
 .w  a    w
  +       +
 .|       |
  +       +
 .wp p   pw
  +       +
 L|       |
  +       +
 .wp p   pw
  +       +
 .|       |
  +-+-+(+-+
""",
    roof=True,
)

RUIN = draw(
    "Ruin",
    """
+-+-+ +s+-+-+
|        r  |
+           +
s
+-+ +-+     +
     r      |
+           +
|           s
+           +
|  r        |
+-+s+ +-+-+s+
""",
    roof=False,
)

SHED = draw(
    "Shed",
    """
  +-+-+w+-+
 .|c      |
  +       +
 L|       w
  +       +
 .|      c|
  +-+ +-+-+
""",
    roof=True,
)

GREENHOUSE = draw(
    "Greenhouse",
    """
+w+w+w+w+w+w+
wb b   b b  w
+           +

+           +
w  b b   b bw
+w+w+w+w+w+w+
""",
    roof=False,
)

ORCHARD = draw(
    "Orchard",
    """
+s+s+ +s+s+s+
s           s
+           +
s  t   t   ts
+           +

+           +
s  t   t   ts
+           +
s           s
+s+s+s+ +s+s+
""",
    roof=False,
)

PEN = draw(
    "Sheep pen",
    """
+f+f+f+f+f+
f         f
+         +
f    h
+         +
f    o    f
+         +
f         f
+f+ +f+f+f+
""",
    roof=False,
    yard=MUD,
)

PADDOCK = draw(
    "Paddock",
    """
+f+f+f+f+f+f+f+
f             f
+             +
f    o
+             +
f             f
+             +
f          h  f
+             +
f             f
+f+f+f+ +f+f+f+
""",
    roof=False,
    yard=MUD,
)

TRACTOR_YARD = draw(
    "Tractor yard",
    """
+ + + + + + +
 T T     c c
+ + + + + + +

+ + + + + + +
 c     T   h
+ + + + + + +
     h
+ + + + + + +
""",
    roof=False,
)

GRAVEYARD = draw(
    "Graveyard",
    """
+s+s+s+ +s+s+
s           s
+           +
s  g   g   gs
+           +
            s
+           +
s  g   g   gs
+           +
s           s
+s+s+s+s+s+s+
""",
    roof=False,
)
