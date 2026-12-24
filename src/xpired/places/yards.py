"""The yards of an industrial park: places without a roof, from a tank farm to a substation."""

from xpired.places.place import draw

CONTAINER_YARD = draw(
    "Container yard",
    """
+ + + + + + + + + +
 C.C   C.C   C
+ + + + + + + + + +
           P C   C
+ + + + + + + + + +
 C   C.C         C
+ + + + + + + + + +
 C         C.C
+ + + + + + + + + +
     C P         C
+ + + + + + + + + +
 C   C   C   B   C
+ + + + + + + + + +
 C       C   C.C
+ + + + + + + + + +
""",
    roof=False,
)

TANK_FARM = draw(
    "Tank farm",
    """
+m+m+m+ +m+m+m+m+
m         m     m
+         +     +
m  O.O    m  O  m
+  . .    +     +
m  O.O          m
+         +m+m+ +
m
+ +i+i+i+ +     +
m  O   G  m  O  m
+         +     +
m        Bm     m
+m+ +m+m+m+m+m+m+
""",
    roof=False,
)

SCRAPYARD = draw(
    "Scrapyard",
    """
+y+y+y+y+y+
yX X   X ry
+         +
y         y
+         +
   X X    y
+         +y+ +y+
y          z    y
+               +
yX   v     X X  y
+               +
yX
+               +
y    r X X     ry
+y+ +y+y+y+y+y+y+
""",
    roof=False,
)

LORRY_PARK = draw(
    "Lorry park",
    """
+i+i+ +i+i+i+ +i+i+
 C       C   C   v
+.+ + + +.+ +.+ + +
 C   C   C   C
+ + +.+ + + + + + +
 V   C       V   v
+ + + + + + + + + +
     V   P
+ + + + + + + + + +
""",
    roof=False,
)

TIMBER_YARD = draw(
    "Timber yard",
    """
+ + + + + +
 x x   E E
+ + + + + +
         x
+ + + + + +
 E E E   x
+ + + + + +

+ + + + + +
 x   x x x
+ + + + + +
 x
+ + + + + +
     d q
+ + + + + +
 l l l l
+ + + + + +
""",
    roof=False,
)

SUBSTATION = draw(
    "Substation",
    """
+*+*+*+*+*+*+
*           *
+           +
*  q|  q|  q*
+   +   +   +
*   |   |   *
+           +
            *
+           +
*I   G     I*
+*+*+*+*+ +*+
""",
    roof=False,
)

BARREL_STORE = draw(
    "Barrel store",
    """
+-+-+w+-+
|B B   B|
+       +
|
+       +
iB   B Bi
+i+ +i+i+
""",
    roof=False,
)

COAL_YARD = draw(
    "Coal yard",
    """
+-+-+s+-+-+s+
|r r|  r|r  |
+   +   +   +
|r  |   |r  |
+   +   +   +
|
+           +
|      O    |
+           +
   r   V    s
+           +
|          R|
+-+s+ +-+s+-+
""",
    roof=False,
)
