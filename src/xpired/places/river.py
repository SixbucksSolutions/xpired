"""A village on a Thai canal: wooden houses by the water, boardwalks, boats, palms and rice."""

from xpired.drawing import DECK, GRASS, WATER
from xpired.places.place import BOAT, draw
from xpired.places.theme import Theme

STILT_HOUSE = draw(
    "Stilt house",
    """
+ +y+w+y+y+w+y+y+ +
 ~yu  y     y  xy~
+ +   +     +   + +
 ~w      d      w~
+ +y+ +(+i+ +   + +
 ~y   y. . .   ?y~
+ +   + .   +   + +
 ~wu  w. t .y   w~
+ .y+(+ + + +w+y+ +
 . 0 . . . . . . ~
+ +i+i+ + +i+i+ + +
 ~ ~ ~ . N ~ ~ ~ ~
+ + + + + + + + + +
 ~ N ~ . ~ ~ N ~ ~
+ + + + + + + + + +
""",
    roof=True,
    steep=True,
    yard=DECK,
)

RAFT_HOUSE = draw(
    "Raft house",
    """
+ + +y+w+y+ + +
 ~i.yu    y~ ~
+ + +     +i+ +
 ~i.w      . .
+ + +     .i+ +
 ~i.   d xy0i~
+ + +:+ +:+ + +
 ~i. . . . .i~
+ +i+i+ +i+i+ +
 ~ N ~ . ~ ~ ~
+ + + + + + + +
""",
    roof=True,
    steep=True,
    yard=DECK,
)

WOODEN_SHOPHOUSE = draw(
    "Wooden shophouse",
    """
+y+ +y+w+w+y+y+ +y+
yx    yu   qy    xy
+   > >     +     +
w    U U       d  w
+     +     +     +
y  n  y    xy  n  y
+ + +w+ +w+y+ + +w+
     3     j     B
+i+ + + + + + + +i+
 . . . . . . . . .
+ +i+ + +i+i+ +i+i+
 N ~ ~ . ~ N N ~ ~
+ + + + + + + + + +
""",
    """
+y+w+y+w+w+y+y+w+y+
yu          yu   xy
+           +     +
w    : :    (     w
+           +     +
yu          y    dy
+w+(+w+y+(+y+w+(+w+
i                 i
+i+i+i+i+i+i+i+i+i+
 . . . . . . . . .
+ + + + + + + + + +
 . . . . . . . . .
+ + + + + + + + + +
""",
    roof=True,
    steep=True,
    yard=DECK,
)

PLANK_HOUSE = draw(
    "Plank house",
    """
+ +y+w+y. +
 ~yu   xy0
+ +     + +
 ~w     y.
+ +     + +
 ~y  d   .
+ +w+ +y. +
 ~i     i0
+ +i+ +i+ +
 ~ ~ . N ~
+ + + + + +
""",
    roof=True,
    steep=True,
    yard=DECK,
)

RICE_BARN = draw(
    "Rice barn",
    """
  +i+i+ +i+i+ +
 .i         i.
  + +y+y+y+ . +
 .  yP P  y iR
  + +     + + +
 .i y        .
  + +y+ +y+ . +
 .i         ih
  +i+ +i+i+i+ +
""",
    roof=True,
    steep=True,
)

TEMPLE_HALL = draw(
    "Temple hall",
    """
  +-+w+-+-+-+w+-+
 .|      a      |
  +             +
 .w             w
  +             +
 .     I   I
  +             +
 .|             |
  +             +
 .s  I   I   I  s
  +s+ + + + + +s+
 . . . . . . . .
  . + + + + + . +
 . Z . . . . . Z
+i+i+i+ + +i+i+i+
 ~ ~ ~ . . ~ ~ ~
+ + + + + + + + +
""",
    roof=True,
    steep=True,
)

RICE_MILL = draw(
    "Rice mill",
    """
+y+y+w+y+ +y+-+-+ +
yP P q      |@ E|.
+           +   + +
w    q          w.
+           +   + +
w    >.>    |   |L
+           +-+ + +
w      P    w. . .
+           + . + +
yP     P     . P .
+y+ +w+y+ +y+ + + +
 . . . . . . . . .
+i+i+ + +i+i+ +i+i+
 N ~ N . ~ N ~ ~ ~
+ + + + + + + + + +
""",
    roof=True,
    yard=DECK,
)

FLOATING_MARKET = draw(
    "Floating market",
    """
+y+y+ + + +y+y+ + +
 3   3     3   3
+ + + + + + + + + +

+i+i+ +i+ +i+ +i+i+
 ~ N ~ ~   ~ N ~ ~
+ + + + + + + + + +
 N ~ ~ N   N ~ ~ N
+ + + + + + + + + +
 ~ ~ N ~   ~ ~ N ~
+i+ +i+i+ +i+i+ +i+

+ + + + + + + + + +
 3     3   0   3
+ + +y+y+ + + +y+y+
""",
    roof=False,
    yard=DECK,
)

COCONUT_GROVE = draw(
    "Coconut grove",
    """
+ + + + + + + + + +
 J       J   J   t
+ + + + + + + + + +
     t         J
+ + + + + + + + + +
 ~ ~ ~   ~ ~ ~ ~ ~
+ + + + + + + + + +
 J   J     t     J
+ + + + + + + + + +
       J     J
+ + + + + + + + + +
 ~   ~ ~ ~ ~ ~   ~
+ + + + + + + + + +
     J   E   J
+ + + + + + + + + +
 t       J       J
+ + + + + + + + + +
""",
    roof=False,
)

JAR_YARD = draw(
    "Jar yard",
    """
+#+#+#+#+#+#+ +
#
+#+ +#+#+#+#+ +
 0         E E
+ + + + + + + +
   0 0   0   0
+ + + + + + + +

+ + + + + + + +
 0 0 0   0 0
+ + + + + + + +
     0 0   0 0
+ + + + + + + +
""",
    roof=False,
)

FISH_FARM = draw(
    "Fish farm",
    """
+ + + + + + + + +
 ~ ~   ~ ~   N ~
+f+f+ +f+f+ +f+f+
         B
+f+f+ +f+f+ +y+y+
 ~ ~f f~ ~f y   y
+ + + + + + +   +
 ~ ~f f~ ~f    cy
+f+f+ +f+f+ +y+w+
   B
+f+f+ +f+f+ +f+f+
 ~ ~   ~ N   ~ ~
+ + + + + + + + +
""",
    roof=False,
    yard=DECK,
)

BOAT_LANDING = draw(
    "Boat landing",
    """
+y+y+ + +y+y+
yj       j jy
+ + + + + + +

+i+ +i+i+ +i+
 ~   ~ ~   ~
+ + + + + + +
 N   N ~i iN
+ + + + + + +
 ~i        ~
+ +i+i+i+i+ +
""",
    roof=False,
    yard=DECK,
)

THEME = Theme(
    main=(
        STILT_HOUSE,
        WOODEN_SHOPHOUSE,
        TEMPLE_HALL,
        RICE_MILL,
        FLOATING_MARKET,
        COCONUT_GROVE,
    ),
    others=(
        STILT_HOUSE,
        RAFT_HOUSE,
        WOODEN_SHOPHOUSE,
        PLANK_HOUSE,
        RICE_BARN,
        TEMPLE_HALL,
        COCONUT_GROVE,
        JAR_YARD,
        FISH_FARM,
        BOAT_LANDING,
    ),
    where="on the canal",
    by_creek="on the canal",
    ground=GRASS,
    road=WATER,
    path=DECK,
    clutter="JJ770bZ",
    streets=True,
    parked=BOAT,
    more_places=(4, 6),
    fields=(2, 4),
    woods=(1, 3),
    water=40,
    trees="JJJ77b",
    crops="hhR",
    borders="m",
)
