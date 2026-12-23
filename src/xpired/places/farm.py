"""The farm: a house, the buildings around it and what stands in the fields."""

from xpired.drawing import MUD
from xpired.places.place import draw

FARMHOUSE = draw(
    "Farmhouse",
    """
  +-+w+-+->->-+-+
 .|     |  U U  |
  +     +       +
 .w     |    d  |
  +     +       +
 .|     (       (
  +     +       +
 .|  d  |       w
  +     +       +
 .|     |       |
  +-+w+-+(+-+-+w+
""",
    """
  +-+w+-+-+-+-+-+
 .|u    |  : :  |
  +     +       +
 .w     (       w
  +     +-+(+-+-+
 .|x    |      u|
  +-+(+-+       +
 .|     (       w
  +     +       +
 .|n   u|  Q   x|
  +-+w+-+-+w+-+-+
""",
    roof=True,
    steep=True,
)

COTTAGE = draw(
    "Cottage",
    """
  +-+-+w+-+-+
 .|         |
  +         +
 .w      d  (
  +         +
 .|  d      |
  +         +
 .|         w
  +-+(+-+w+-+
""",
    roof=True,
    steep=True,
)

BARN = draw(
    "Barn",
    """
  +-+->->-+-+-+
 .|h   U U   h|
  +           +
 .
  +           +
 .       T
  +           +
 .|h          |
  +           +
 .|h h       h|
  +-+-+w+-+-+-+
""",
    """
  +-+-+-+-+-+-+
 .|: : : :   h|
  +       +   +
 .|: : : :i   |
  +       +   +
 .|: : : :i  hw
  +       +   +
 .|: : : :i   |
  +       +   +
 .|: : : :ih h|
  +-+-+-+-+-+w+
""",
    roof=True,
    steep=True,
)

STABLE = draw(
    "Stable",
    """
  +-+w+-+w+-+w+-+
 .|h  f   f    h|
  +   +   +     +
 .|   f   f     |
  +   +   +     +
 .)             )
  +-+(+-+-+(+-+-+
""",
    roof=True,
    steep=True,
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
 .|       |
  +       +
 .wp p   pw
  +       +
 .|       |
  +-+-+(+-+
""",
    roof=True,
    steep=True,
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
+g+g+g+g+g+g+
gb b   b b  g
+           +

+           +
g  b b   b bg
+g+g+g+g+g+g+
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
