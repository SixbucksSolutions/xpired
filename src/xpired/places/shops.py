"""Shops and other businesses: glass at the front, brick at the back."""

from xpired.drawing import STREET
from xpired.places.place import draw

BARBER_SHOP = draw(
    "Barber shop",
    """
  +-+-+(+
 .|x    |
  +     +
 L|     |
  +     +
 .|n   j|
  +     +
 .w     w
  +g+<+g+
""",
    roof=True,
)

CAFE = draw(
    "Cafe",
    """
+-+-+-+(+-+
|x        w
+         +
|n n     d|
+         +
w         |
+g+<+g+g+-+
i      diL
+       +
id       .
+i+i+ +i+
""",
    roof=True,
)

BAKERY = draw(
    "Bakery",
    """
+-+-+-+-+-+
|q q q   x|
+         +
(         |
+         +
|    d    w
+-+-+w+(+-+
 L|       |
  +       +
 .|  n n n|
  +       +
 .w       w
  +g+g+<+g+
""",
    roof=True,
)

DINER = draw(
    "Diner",
    """
      +-+(+-+
 . . .|q    |
      +     +
 . . L|    x|
+-+-+-+w+(+w+
|           |
+           +
w  n n n    w
+           +
<           w
+           +
wd   d     dw
+g+g+g+<+g+g+
""",
    roof=True,
)

REPAIR_SHOP = draw(
    "Repair shop",
    """
+-+-+}+-+
|x     x|. .
+       +
w       |L .
+       +-+-+
|  v   V|  n|
+       +   +
|B      (   w
+       +   +
|       |   |
+ + +-+ +g+<+
""",
    roof=True,
    yard=STREET,
)

BANK = draw(
    "Bank",
    """
+-+}+-+-+-+}+-+
|    d  |    r|
+       +     +
|       |x    |
+-+-+(+-+]+}+]+
|             |
+             +
|  n n n n n  |
+             +
w      d      w
+             +
|Q           Q|
+-+g+g+<+g+g+-+
 L I       I .
  + + + + + +
""",
    roof=True,
)

GAS_STATION = draw(
    "Gas station",
    """
+-+-+-+(+-+-+
|           |. .
+           +
|  n   x x  |L .
+           +
w  n        w. .
+g+g+<+g+g+-+
 . .           I
    + + + + + + +
 . .   $ v   $
    + + + + + + +
 . .   $   v $
    + + + + + + +
 . . I         I
    + + + + + + +
""",
    roof=True,
    yard=STREET,
)

GROCERY = draw(
    "Grocery",
    """
+-+-+w+-+-+-+
|c P        }. . .
+           +
|          c|. L .
+-+-+(+-+-+-+-+-+-+
|                q|
+                 +
|  x   x   x   d  w
+                 +
|  x   x   x   d  |
+                 +
<                 w
+                 +
w  n   n       R  w
+g+g+g+g+g+ + +g+g+
""",
    roof=True,
)
