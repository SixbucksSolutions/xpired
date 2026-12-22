"""Shops and other businesses: glass at the front, brick at the back."""

from xpired.drawing import STREET
from xpired.places.place import draw

BARBER_SHOP = draw(
    "Barber shop",
    """
  +-+-+ +
 .|x    |
  +     +
 L|     |
  +     +
 .|n   j|
  +     +
 .w     w
  +w+ +w+
""",
    roof=True,
)

CAFE = draw(
    "Cafe",
    """
+-+-+-+ +-+
|x        w
+         +
|n n     d|
+         +
w         |
+w+ +w+w+-+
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
          |
+         +
|    d    w
+-+-+w+ +-+
 L|       |
  +       +
 .|  n n n|
  +       +
 .w       w
  +w+w+ +w+
""",
    roof=True,
)

DINER = draw(
    "Diner",
    """
      +-+ +-+
 . . .|q    |
      +     +
 . . L|    x|
+-+-+-+w+ +w+
|           |
+           +
w  n n n    w
+           +
            w
+           +
wd   d     dw
+w+w+w+ +w+w+
""",
    roof=True,
)

REPAIR_SHOP = draw(
    "Repair shop",
    """
+-+-+ +-+
|x     x|. .
+       +
w       |L .
+       +-+-+
|  v   V|  n|
+       +   +
|B          w
+       +   +
|       |   |
+ + +-+ +w+ +
""",
    roof=True,
    yard=STREET,
)

BANK = draw(
    "Bank",
    """
+-+ +-+-+-+ +-+
|    d  |    r|
+       +     +
|       |x    |
+-+-+ +-+]+ +]+
|             |
+             +
|  n n n n n  |
+             +
w      d      w
+             +
|Q           Q|
+-+w+w+ +w+w+-+
 L I       I .
  + + + + + +
""",
    roof=True,
)

GAS_STATION = draw(
    "Gas station",
    """
+-+-+-+ +-+-+
|           |. .
+           +
|  n   x x  |L .
+           +
w  n        w. .
+w+w+ +w+w+-+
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
|c P         . . .
+           +
|          c|. L .
+-+-+ +-+-+-+-+-+-+
|                q|
+                 +
|  x   x   x   d  w
+                 +
|  x   x   x   d  |
+                 +
                  w
+                 +
w  n   n       R  w
+w+w+w+w+w+ + +w+w+
""",
    roof=True,
)
