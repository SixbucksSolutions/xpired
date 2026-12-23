"""The farmstead: working buildings and homes that stand in open country on an old farm."""

from xpired.places.place import draw

WINDMILL = draw(
    "Windmill",
    """
  +-+w+-+
 .|     |.
+-+     +-+
|      B  |
+         +
w    q
+         +
|  P      |
+-+     +w+
 .|     |.
  +-+ +-+
""",
    roof=True,
    steep=True,
)

DAIRY = draw(
    "Dairy",
    """
+w+-+w+-+w+-+w+-+
|  hi   i  hi   |
+   +   +   +   +
       R
+   +   +   +   +
|   i       ih  |
+-+ +-+-+ + +-+w+
|o    |L . . . .f
+     +         +
|o     . . . . .f
+-+w+-+f+ +f+f+f+
""",
    roof=True,
)

HENHOUSE = draw(
    "Henhouse",
    """
+y+w+y+f+
yh   xy.f
+     + +
       .f
+y+y+y+ +
f. . . .f
+       +
f. . . .
+f+ +f+f+
""",
    roof=True,
    steep=True,
)

GRANARY = draw(
    "Granary",
    """
+-+ + +-+ +
w       |.
+       +
|P     c|O
+y+y+   +
|       w.
+       +
)    P  |O
+       +
|       |L
+y+y+   +
|B     c|O
+       +
w       |.
+-+-+(+-+
""",
    roof=True,
)

SMITHY = draw(
    "Smithy",
    """
+-+w+-+-+-+-+
|   |B q q E|
+   +       +
|c          w
+   +       +
    |  d
+-+-+       +
 . . I     I
    + + + + +
""",
    roof=True,
    steep=True,
)

CIDER_HOUSE = draw(
    "Cider house",
    """
+-+w+-+-+
|c      |. . .
+       +
w    q   . . .
+       +
|P     B|. L .
+-+-+   +-+-+w+
 . .|
    +         +
 . .w  B   B  w
    +         +
 . .|  B   B  |
    + +-+w+-+-+
""",
    roof=True,
)

MANOR = draw(
    "Manor",
    """
+-+w+-+w+-+-+w+-+w+
|x    |     |  Q  |
+     +     +     +
w     (  d  |     w
+     +     +     +
|Q    |     (     (
+-+ +-+-+<+w+-+w+-+
|u    |. . . . . Ls
+     +   +e+e+   +
w     (. . . . . .s
+-+-+(+           +
|u    w. . . . . .s
+     +           +
w    x|. . . . . .s
+-+(+-+s+s+ + +s+s+
""",
    roof=True,
)

BUNKHOUSE = draw(
    "Bunkhouse",
    """
+y+w+y+w+y+w+y+y+y+
yu   u   u  y  x  y
+           +     +
       d          w
+           +     +
y  u       uyn    y
+y+y+w+ +w+y+y+y+ +
 I j       I . . .
+i+i+i+ +i+i+
""",
    roof=True,
    steep=True,
)
