"""An old highway stop in the desert: motel rooms, parked cars, mud walls and dry ground."""

from xpired.drawing import PAVEMENT, SAND, STREET
from xpired.places.place import draw
from xpired.places.theme import Theme

MOTOR_COURT = draw(
    "Motor court",
    """
+-+w+-+w+-+w+w+w+-+
|u  yu  yu  |x   n|
+   +   +   +     +
|   y   y   |  n  w
+-+ +w+(+w+<+w+ +-+
     . . . . . . L
+-+-+ + + . + . + +
|u  w. . . v . v .
+   + . + + + + + +
w   (. v . . . . .
+y+y+ + + + + + + +
|u  w. . . . . . .
+   + + + - - - + +
w   (. . . . . . .
+y+y+ . + - - - + +
|u  w. v . . . . .
+   + + + + + + . +
|   (. . . . . . I
+w+-+ + + + + + + +
""",
    roof=True,
    yard=STREET,
)

MOTEL_ROW = draw(
    "Motel row",
    """
+-+w+-+w+(+-+w+w+-+
|u dyu  | |u  y  u|
+   +   + +   +   +
|   y   | |    d  |
+(+w+(+w+(+(<-<-+w+
|            U U  |
+ .i+ .i+ .i+ . + +
 . v . v . v . V L
+ + + + + + + + + +
""",
    """
+-+w+-+w+-+-+w+-+w+
|u dyu  |u  y  u x|
+   +   +   +     +
|   y   |   (     |
+(+w+(+w+(+w+-+-+ +
|            : :  |
+i+i+i+i+i+i+i+i+i+
 . . . . . . . . .
+ + + + + + + + + +
""",
    roof=True,
    yard=STREET,
)

ROADSIDE_GRILL = draw(
    "Roadside grill",
    """
+ + + +-+-+(+-+ + +
 . . .|q q   c|. .
+ + + +       . + +
 . . L|       |z .
+w+w+-+-+w+w+(+-+w+
wd               dw
+                 +
<    n n n n      w
+                 +
wd   d       d   dw
+g.g+g+g+<+g.g+g.g+
 . v . . . . v . I
+ + + + + + + + + +
""",
    roof=True,
    yard=STREET,
)

OLD_GARAGE = draw(
    "Old garage",
    """
.f+f.f+ +f.f+f.f+
fX . v . . X . Bf
+ + + + + + + + +
f. . . . . . . L
+-+ + +-+w+-+-+-+
|x       B|    x|
+         +     +
w  v   V  (     w
+         +     +
|         |n    w
+ + +-+(+-+g+<+g+
 . . . . .
+ . + + +       +
 . v . . . I $ I
+ + + + + + + + +
""",
    roof=True,
    yard=STREET,
)

TRADING_POST = draw(
    "Trading post",
    """
+#+#+#+#+#+w+#+#+#+
#c   P#x         x#
+     +           +
(     (    d   d  w
+     +           +
#B   c#  n n      #
+#+w+#+           +
 . . L#0       d  w
+ + + +#+g+<+g+g+#+
 . . .         j
. . + +           +
 $ v . I     I   I
+ + + + +i+ + +i+ +
""",
    roof=True,
)

ADOBE_HOUSE = draw(
    "Adobe house",
    """
+#+w+#+#+#+w+#+#+
#u    #  d     ?#
+     +         +
#              n#
+ +#+(+w+#+(+w+#+
#   #        . .
+   +:+ + +:+ + +
#x  w. . . . . .s
+#+ + + . + + + +
#   (. . W . . .s
+   + + + + . + +
wu  #. . . . ? .
+   + . + + + + +
#   #L t . . . .s
+#+#+s+s+ +s+s+s+
""",
    roof=True,
)

TRAILER_COURT = draw(
    "Trailer court",
    """
+y+w+y+y+w+y+ + +
yu  yn     dw. .
+   +       + . +
w           y. o
+w+y+ +y+w+y+ + +
 . L     . . . .
+ + +   + + . + +
 . .   v . . & .
. + +   + + + + +
 B .     . . . .
+ + +w+ +y+w+y+w+
 . .yQ     ny   w
. + +       +   +
 v .   d       uy
+ + +y+w+y+ +w+y+
""",
    roof=True,
)

WATER_TOWER = draw(
    "Water tower",
    """
+ +f+f+ +f+f+
 I     I
+           +
f  O.O     Gf
+  . .      +
   O.O
+           +
 I     I %  f
+           +
f      %    f
+f+f+ +f+f+f+
""",
    roof=False,
)

EMPTY_POOL = draw(
    "Empty pool",
    """
+f+f+ +f+f+f+f+f+
fJ   j     j    f
+ ^ - - - - + + +
f               f
+ - - - - - - + +
f    r
+ + + - - - - + +
fj             jf
+ + + + + + + + +
f  q B       J  f
+f+f+f+f+ +f+f+f+
""",
    roof=False,
)

DRIVE_IN_LOT = draw(
    "Drive-in lot",
    """
+ +y+y+y+y+y+y+y+ +
 . . . . . . . . .
+ + + + + + + + + +
 . . . . . . . . .
.m+m.m+ +m.m+m.m+ +
 v . v . . v . v .
+ + + + + + + + + +
 . . . . . . . . .
+m.m+ +-+w+-+ +m.m+
 . v .|q    w. . v
+ + + +     + + + +
 . . .   n  |L . .
+ + + +-+w+ + + + +
 . . . . . . . . .
+m.m+m+ +m.m+ +m.m+
 . v . . . v . . v
+ + + + + + + + + +
""",
    roof=True,
    yard=STREET,
)

DRY_WASH = draw(
    "Dry wash",
    """
+ + + + + + + + +
 6     b     6
< - ^ - - + + + +
   k           b
< - - - - - ^ - +
       k
+ + + - - v - > +
   b         k
+ + + + + + + + +
 k     6     b
+ + + + + + + + +
""",
    roof=False,
)

CAR_GRAVEYARD = draw(
    "Car graveyard",
    """
+ +y+y+y+ + + +
 b     r   v B
+ + + + + + + +
 X v   v X
+ + + + + + + +
              f
+ + + + + +f+f+
 v   X v   b v
+ + + + + + + +

+ + + + + + + +
   v v   X   v
+ + + + + + + +
""",
    roof=False,
)

THEME = Theme(
    main=(
        MOTOR_COURT,
        MOTEL_ROW,
        ROADSIDE_GRILL,
        OLD_GARAGE,
        TRADING_POST,
        ADOBE_HOUSE,
        TRAILER_COURT,
        DRIVE_IN_LOT,
    ),
    others=(
        MOTEL_ROW,
        ROADSIDE_GRILL,
        OLD_GARAGE,
        TRADING_POST,
        ADOBE_HOUSE,
        TRAILER_COURT,
        WATER_TOWER,
        EMPTY_POOL,
        DRIVE_IN_LOT,
        DRY_WASH,
        CAR_GRAVEYARD,
    ),
    where="on the old highway",
    in_woods="among the cactus",
    ground=SAND,
    road=STREET,
    path=PAVEMENT,
    clutter="666bbkkkvr",
    streets=True,
    parked="vvvvVX",
    more_places=(3, 5),
    woods=(0, 2),
    trees="66bk",
)
