"""Outdoor places in a small town, from the playground to the back alley."""

from xpired.places.place import draw

PLAYGROUND = draw(
    "Playground",
    """
+f+f+f+f+ +f+
ft          f
+       +y+ +
f    Y  y y f
+       + + +
     Y Y    f
+           +
f           f
+ +i+i+     +
fj         tf
+f+ +f+f+f+f+
""",
    roof=False,
)

CAR_PARK = draw(
    "Car park",
    """
+i+i+i+i+i+i+
 v V   v    i
+           +
            i
+           +
 t v V   v
+           +
   v     V t
+           +
i
+           +
i  v V     v
+ +e+e+e+e+e+
""",
    roof=False,
)

FOUNTAIN_PARK = draw(
    "Fountain park",
    """
+ + + + + + + +
    e     e
+   +     +   +
   t       t b
+e+           +
     j
+             +
       F
+             +
         j
+           +e+
 b t       t
+   +     +   +
    e     e
+ + + + + + + +
""",
    roof=False,
)

MARKET_SQUARE = draw(
    "Market square",
    """
+y+y+ +y+y+ + + +
y     y        c
+     +         +
 n n   n n
+             +y+
             n  y
+               +
   R   W     n  y
+               +
         c
+               +
   n n     n n
+     +   +     +
      y  cy
+ +y+y+ + +y+y+ +
""",
    roof=False,
)

BUS_STOP = draw(
    "Bus stop",
    """
+ +w+w+w+ +
 tw  j  wB
+ +     + +

+         +
 = = =
+ + + + +i+
""",
    roof=False,
)

MEMORIAL = draw(
    "Memorial",
    """
+e+e+e+ +e+
e  j      e
+         +
          e
+         +
e  I M I  e
+         +
e
+         +
e      j  e
+e+ +e+e+e+
""",
    roof=False,
)

BUILDING_SITE = draw(
    "Building site",
    """
+-+-+w+s+s+ + + +
|     |  rs
+     +   +     +
|  E  |        P
+     +   +     +
s         |
+-+s+ +s+-+     +
|     |      q
+     +         +
      s  P
+     +         +
s  r  s      C C
+s+-+-+ + + + + +
""",
    roof=False,
)

BACK_ALLEY = draw(
    "Back alley",
    """
+ + + +
|     |
+     +
|z    |
+     +
|
+ +y+y+
|    c|
+     +
      |
+     +
|    z|
+ + + +
""",
    roof=False,
)
