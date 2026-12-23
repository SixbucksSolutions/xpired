"""An old quarter of a Japanese town: deep wooden houses, paper rooms, gardens and lanes."""

from xpired.drawing import COBBLES, DIRT, GRASS, PAVEMENT, SAND
from xpired.places.place import draw
from xpired.places.theme import Theme

MERCHANT_HOUSE = draw(
    "Merchant house",
    """
+ +y+/+y+
y /     y
+ + + + +
w      dw
+ +/+ ./+
y  . . 7y
+ + . + +
y  . 1 .y
+ +/+/+ +
y  ?/x  y
+ + + + +
y /  d  y
+ + +/+ +
y    x  y
+ + + + +
y  n n  y
+ +:+:+ +
""",
    roof=True,
    steep=True,
    yard=GRASS,
)

BATHHOUSE = draw(
    "Bathhouse",
    """
    +y+y+(+y+
 . .|@     E|. .
+-+w+-+ + +-+w+-+
|~ ~    y    ~ ~|
+ + + + + + + + +
|~ ~   oy    ~ ~|
+/+/+ +/+/+ +/+/+
wx j    y    j xw
+ + + + + + + + +
|      n n      |
+-./+(+y.y+(+/+-+
 . K . . 1 . . .
+ + + + + + + + +
""",
    roof=True,
    steep=True,
)

TEA_HOUSE = draw(
    "Tea house",
    """
+:+:+/+y+/+
:. ./     y
+ + + + + +
 . .   d  /
+ . +/+ +/+
e. 1 . . .
+ + + . + +
e. . . k .:
+ . + + . +
:. j . . t:
+:+:+ +:+:+
""",
    roof=True,
    steep=True,
    yard=GRASS,
)

NOODLE_COUNTER = draw(
    "Noodle counter",
    """
+y+/+/+ +
y    d  /
+ + +/./+
y  . L 7y
+ + +/+/+
y    ? xy
+ + + + +
y  n n  w
+ + + + +
/       y
+ +:+ .:+ +
 . . . j .
+ + + + +
""",
    roof=True,
)

CLAY_STOREHOUSE = draw(
    "Clay storehouse",
    """
+#+#+w+#+ +
#c c   B#.
+ + + + + +
w       (.
+ + + + + +
#x   P  #.
+ + + + + +
#x     B#.
+#+(+w+#+ +
""",
    roof=True,
    steep=True,
)

INN = draw(
    "Inn",
    """
+y+w+y+y+w+y+y+w+y+
y  d  /  u  /  d  y
+ + + + + + + + + +
w     /     /     w
+/+ +/+/+ >/>/+ +/+
(          U U    /
+ + +i+i+ +i+i+ + +
w   /. ~ ~ . b . .
+ + + + + . + + + +
y   /. ~ . 1 . . .
+ + +y+/+ +/+y+ +y+
y  n      /  ?   xy
+ + + + + + + + + +
yx           d   0y
+y+:+(+:+y+/+w+(+y+
""",
    """
+y+w+y+y+w+y+y+w+y+
y  u  /    u/  u  y
+ + + + + + + + + +
w     /           w
+/+ +/+/+ +/+/+ +/+
w          : :    w
+w+y+w+w+y+y+y+w+y+
 . . . . . . . . .
+ + + + + + + + + +
 . . . . . . . . .
+ + + + + + + + + +
 . . . . . . . . .
+ + + + + + + + + +
 . . . . . . . . .
+ + + + + + + + + +
""",
    roof=True,
    steep=True,
    yard=GRASS,
)

NEIGHBORHOOD_SHRINE = draw(
    "Neighborhood shrine",
    """
+ . + . + . + +
 . t . 8 . t .
+ +y+ +/+/+y+ +
 .y    a    y.
+ + + + + + + +
 .w         w.
+ +i. + . +i+ +
 . . M . M . .
+ + + + + + + +
s. . . . . . .s
+ . . + . + + +
s. W 1 . 1 . .s
+ + + + + . + +
s. . . . . j .s
. + . + . + . +
st . 1 . 1 . ts
+s+s. + . +s+s+
 . . I . I . .
+ + + + + + + +
""",
    roof=True,
    steep=True,
    yard=SAND,
)

POND_GARDEN = draw(
    "Pond garden",
    """
+e+e+e+ +e+e+e+e+
et     b   1   te
+ + + + + + + + +
e  ~ ~i i~ ~    e
+ + + + + + + + +
   ~ ~i i~ ~ ~ k
+ + + + + + + + +
 1   ~i i~ ~
+ + + + + + + + +
e        ~     je
+ + + + + + + + +
eb k         7 7e
+e+e+e+e+ +e+e+e+
""",
    roof=False,
    yard=GRASS,
)

BAMBOO_GROVE = draw(
    "Bamboo grove",
    """
+ + + + + + +
 7 7     7 7
+ + + + + + +
   7 7     7
+ + + + + + +
 7     1
+ + + + + + +
 7 7     7 7
+ + + + + + +
   7 7     7
+ + + + + + +
""",
    roof=False,
    yard=GRASS,
)

DYE_YARD = draw(
    "Dye yard",
    """
+f+f+ +f+f+f+f+
fW   o o   o Ef
+ + + + + + + +

+ +{+{+ +{+{+ +

+{+{+ +{+{+{+ +
f
+ + + + + + + +

+ +{+{+{+ +{+{+
f0           Rf
+f+f+f+ +f+f+f+
""",
    roof=False,
    yard=DIRT,
)

FENCED_LANE = draw(
    "Fenced lane",
    """
+y+ +y+y+y+:+ +y+y+
 0     9   Z     c
+ + + + + + + + + +
      {       {
+ + + + + + + + + +
   0     B     9 Z
+y+y+:+ +y+y+y+y+ +
""",
    roof=False,
    yard=PAVEMENT,
)

MORNING_MARKET = draw(
    "Morning market",
    """
+{+{+{+ +{+{+{+
{             {
+ + + + + + + +
   3 3   3 3
+ + + + + + + +
         d
+ + + + + + + +
 B           E
+ + + + + + + +
 3 3   3 3   3
+{+{+ +{+{+ +{+
""",
    roof=False,
)

THEME = Theme(
    main=(
        MERCHANT_HOUSE,
        BATHHOUSE,
        INN,
        NEIGHBORHOOD_SHRINE,
        POND_GARDEN,
        DYE_YARD,
    ),
    others=(
        INN,
        *(MERCHANT_HOUSE,) * 3,
        *(TEA_HOUSE,) * 2,
        *(NOODLE_COUNTER,) * 2,
        *(BAMBOO_GROVE,) * 2,
        CLAY_STOREHOUSE,
        DYE_YARD,
        POND_GARDEN,
        FENCED_LANE,
        MORNING_MARKET,
    ),
    where="in the old quarter",
    ground=COBBLES,
    road=PAVEMENT,
    path=PAVEMENT,
    clutter="77tbbZ019",
    more_places=(5, 8),
    fields=(2, 4),
    woods=(1, 2),
    water=40,
    trees="7777b",
    crops="bbb01",
    borders=":yye",
    by_stream="by the river",
    in_woods="by the bamboo",
)
