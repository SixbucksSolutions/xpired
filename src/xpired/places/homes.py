"""The homes of a small town, from a trailer to a block of apartments."""

from xpired.places.place import draw

BUNGALOW = draw(
    "Bungalow",
    """
+w+-+<+-+w+-+
|  u|  d   n|
+   +       +
w   (      n|
+   +       +
|x  |Q      w
+-+w+-+(+-+w+
 . .i. . . .i
    +i+i+ +i+
""",
    roof=True,
    steep=True,
)

DUPLEX = draw(
    "Duplex",
    """
+w+-+(+-+(+w+
|  n  |n    |
+     +     +
w     |     w
+ +-+-+-+-+ +
|  d Q|u    |
+     +     +
|     |x    |
+w+(+-+-+(+w+
f. . .f. . .f
+f+ +f+f+ +f+
""",
    roof=True,
    steep=True,
)

CORNER_HOUSE = draw(
    "Corner house",
    """
  +-+-+w+-+
 L|u|    n|
+-+ +     +
w   |     (
+-+(+-+ +-+
|x        w
+         +
w    d    |
+       + +
|Q       .
+-+w+-+w+
""",
    roof=True,
)

FAMILY_HOME = draw(
    "Family home",
    """
+-+w+w+-+
|u  |  n|. .
+   +   +
w   |   (. .
+-+ +   +
|  d    |. .
+       +-+-+
w  Q    (  x|
+ > >   +   +
|  U U  |  v|
+-+-+-+<+   +
e. . . .|   |
+e+e+ +e+   +
""",
    """
+-+w+-+-+
|u  |  n|. .
+   +   +
w   (   w. .
+-+-+   +
|  u|   |. .
+   +   +
w   (   |. .
+ +-+   +
|  : :  |. .
+-+-+-+w+
 . . . . . .
+ + + + +
""",
    roof=True,
    steep=True,
)

TRAILER_HOME = draw(
    "Trailer home",
    """
+y+w+y+(+y+y+
yu       n ny
+   +       +
w   yQ      w
+y+w+y+w+(+y+
 L . .i. . .
      +i+i+i+
""",
    roof=True,
)

APARTMENT_BLOCK = draw(
    "Apartment block",
    """
  +-+w+w+-+-+w+w+-+
 .|u  |  n|d  |  u|
  +   +   +   +   +
 .w   |   |   |   w
  +   +   +   +   +
 .|      Q|n      |
  +-+-+(+-+-+(+-+-+
 .<               <
  +-+(+-^   +-+-+(+
 .|n    |U  |d    |
  +     ^   +     +
 .w     |U  |     w
  +     +   +     +
 L|d   u|   |n   u|
  +-+w+-+-+<+-+w+-+
""",
    """
  +-+w+w+-+-+w+w+-+
 .|u  |  n|n  |  u|
  +   +   +   +   +
 .w   |   |   |   w
  +   +   +   +   +
 .|x     Q|Q     x|
  +-+-+(+-+-+(+-+-+
 .w               w
  +-+(+-+ v +-+-+(+
 .|     |: U|     |
  +     + v +     +
 .w     |: U|     w
  +     +   +     +
 .|n u  (   |d   u|
  +-+w+-+-+w+-+w+-+
""",
    """
  +-+w+w+-+-+w+w+-+
 .|u  |  n|u  |  x|
  +   +   +   +   +
 .w   |   |   |   w
  +   +   +   +   +
 .|      d|d     Q|
  +-+-+(+-+-+(+-+-+
 .w               w
  +-+(+-+   +-+-+(+
 .|     |  :|     |
  +     +   +     +
 .w     |  :|     w
  +     +   +     +
 .|n   u|   |x   u|
  +-+w+-+-+w+-+w+-+
""",
    roof=True,
)

PATIO_HOUSE = draw(
    "Patio house",
    """
+-+-+w+w+-+-+w+-+
|n n  |        x|
+     +         +
(     |  Q      w
+     +         +
|  d            |
+-+-+-+ +g+ + +g+
|u    | g. . . .s
+     + +       +
w       |. . . .s
+-+-+-+ + +e+e+ +
w       <. . . .
+     + +       +
|u   x| |L . . .s
+-+w+-+(+s+s+s+s+
""",
    roof=True,
)

BOARDING_HOUSE = draw(
    "Boarding house",
    """
+-+w+w+-+<+-+w+-+
|u  |      x|  n|
+   +       +   +
w   (  d d  (  n|
+-+-+       +-+-+
w               w
+   +w+(+-+w+   +
|  u|. . . .|u  |
+-+-+       +-+-+
w   (. . . .(   w
+   +       +   +
|u  |L . . .|  u|
+-+w+s+ + +s+w+-+
""",
    roof=True,
)
