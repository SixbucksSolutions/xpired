"""Open country and farmland: places without a roof, from a well to a stone circle."""

from xpired.places.place import draw

WELL = draw(
    "Well",
    """
+s+ +s+
s     s
+     +
   W  s
+     +
s    ts
+s+ +s+
""",
    roof=False,
)

BEE_YARD = draw(
    "Bee yard",
    """
+e+e+e+e+ +
e
+         +
e  H H   H
+         +
e
+         +
e  H   H H
+         +
         t
+f+ +f+f+f+
""",
    roof=False,
)

STONE_CIRCLE = draw(
    "Stone circle",
    """
+ + + + + + + +
     I   I
+ + + + + + + +
   k
+ + + + + + + +
 I     k     I
+ + + + + + + +
       a
+ + + + + + + +
 I
+ + + + + + + +
           k
+ + + + + + + +
     I   I
+ + + + + + + +
""",
    roof=False,
)

VINEYARD = draw(
    "Vineyard",
    """
+s+s+s+ + + + + + +
s
+   +e+e+e+e+ +e+e+
s  R         B
+   +e+e+ +e+e+e+e+
s      E
+   +e+e+e+e+e+ +e+
sc             c
+   +e+ +e+e+e+e+e+
s        h
+   +e+e+e+ +e+e+e+
""",
    roof=False,
)

CAMPSITE = draw(
    "Campsite",
    """
+y+y+ + + + + +
           V.V
+y+y+ + + + + +
       l
+ + + + + + + +
 E   l   l   d
+ + + + + + + +

+ + + + + +y+y+
  y y  B
+ + + + + +y+y+
 ty y
+ + + + + + + +
""",
    roof=False,
)

TIMBER_CLEARING = draw(
    "Timber clearing",
    """
+ + + + + + + + +
 t     t       t
+ + + + + + + + +
     E E E   E
+ + + + + + + + +
 t           E
+ + + + + + + + +
     l l l     T
+ + + + + + + +.+
 E             T
+ + + + + + + + +
 E   E E   t
+ + + + + + + + +
""",
    roof=False,
)

BURNED_HOUSE = draw(
    "Burned house",
    """
+-+s+ +s+-+
|         s
+         +
s  r         t
+         +
       l  s
+         +
s        I|
+s+ +s+s+s+s+s+-+
s        I      |
+               +
     r     l    s
+               +
|            r  s
+-+s+s+s+ +s+s+s+
""",
    roof=False,
)

SUNKEN_LANE = draw(
    "Sunken lane",
    """
+ + + + + + + + + +
   t     b
< - - ^ - + + + + +
     R       t
< - - - - - - - > +
           l
+ + + + - v - - > +
   b         k
+ + + + + + + + + +
     t         b
+ + + + + + + + + +
""",
    roof=False,
)

# In the drawing, slopes lead up from the left, the top and the bottom. The right side is a cliff.
HILLOCK = draw(
    "Hillock",
    """
+ v v v v +

> 4 v v v +

> > 8 8 8 +
       b
> > 8 8 8 +
         k
> > 8 8 8 +
     t
> 4 ^ ^ ^ +

+ ^ ^ ^ ^ +

+ + + + + +
""",
    roof=False,
)
