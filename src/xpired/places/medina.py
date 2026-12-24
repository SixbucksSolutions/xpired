"""The old city of a Moroccan town: courtyard houses, workshops, roofed lanes and flat roofs."""

from xpired.drawing import COBBLES, DIRT
from xpired.places.place import draw
from xpired.places.theme import Theme

RIAD = draw(
    "Riad",
    """
+#+w>#>#+w+#+#+w+#+
#Q   U U   Q|u   x#
+           + + + +
#      d          #
+-+-.-+w+(+w.-+ +-+
#x  |t . . . Z|  u#
+   +   .     +   +
(   (. . F . .(   #
+   +       . +   +
#   |L . . . t|x  #
+ +-+-+w+(+-+-+ +-+
#  ?    |   |c   0#
+       + +-+     +
w    d  |   |0    (
+#+w+#+#+#+(+#+w+#+
""",
    """
+#+w+#+#+w+#+#+w+#+
#u   : :    |n   x#
+           +     +
#           (     #
+-+(+w+#+w+#+w+(+-+
#x  |. . . . .|  u#
+   +         +   +
w   w. . . . .w   #
+   +         +   +
#  u|. . . . .|   #
+(+-+         +-+(+
 . L . . . . . . .
+ + + + + + + + + +
 . . . . . . . . .
+ + + + + + + + + +
""",
    roof=True,
)

CARAVAN_INN = draw(
    "Caravan inn",
    """
+#+#+(+#+(+#+w+#+#+
#c    |    x|u   u#
+     +     +     +
w     |     |     w
+-+-+ +-+ +-+ +-+-+
#h  |  I   I  |  c
+   +         +   +
#   (. . . . .(   #
+-+-+   .     +-+-+
#   |L . W . .|0  #
+   +         +   +
     . . . . .
+   + .     . +   +
#0  |. R . . h|   #
+-+ +-+ + +-+-+ +-+
#h    |   |  n   u#
+     +   +       +
#h h      w  j    #
+#+#+#+ + +#+w+#+#+
""",
    roof=True,
)

COVERED_SOUK = draw(
    "Covered souk",
    """
+#+ +#+ +#+w+#+ +#+
#x  |x  |x   c|  x#
+y+ + +w+ + +w+ +y+
#    . .     0    #
+                 +
     . . 3 . .
+                 +
#  0       . .   3#
+w+ + +y+ +w+ + +#+
#x    |c   x|   #L
+#+#+ +#+ +#+ +#+
""",
    roof=True,
)

BATHHOUSE = draw(
    "Bathhouse",
    """
+#+(+#+#+#+w+#+
#j      |    o#
+   .   +     +
#  . F  (    j#
+       +-+ +-+
#j . .  |     #
+-+w+-+-+     +
#o      |  I  (
+       +     +
w  I          #
+       .#+#+(+
#o     @#E L .
+#+#+(+#+
""",
    roof=True,
)

ARCHWAY_HOUSE = draw(
    "Archway house",
    """
+#+w+#+ + +#+#+#+
#u    #. .#    x#
+     +   +     +
#     (. .w  d  #
+-+ +-+ + +     +
#Q    #   #     (
+     +   +#+-+ +
#     w     #   #
+-+ +-+#+ + +   +
#d      #. .(   #
+       +   +   +
(       (. .#0  #
+       +   +   +
#n   x  #L .#x  #
+#+w+#+#+ + +#+(+
""",
    roof=True,
)

BREAD_OVEN = draw(
    "Bread oven",
    """
+#+#+#+#+
#E ? ? x#. .
+       + .
#        . E
+       + .
w  d d  #L E
+       +
#x      w. .
+#+ +w+#+ + +
""",
    roof=True,
)

WEAVING_SHOP = draw(
    "Weaving shop",
    """
+#+#+w+#+
#q   q  #L
+       +
#        .
+-+ +-+ +#+
w  d      #
+         +
#x     c
+#+ +w+#+#+
""",
    roof=True,
)

DYE_YARD = draw(
    "Dye yard",
    """
+#+#+#+ +s+s+ + +
#x ? o   o o
+           +{+{+
#
+   +s+s+   + + +
#o  s~ ~s  o   c
+   +   +   +{+{+
    s~ ~s
+   +s+s+   + + +
#o   o   o   E
+           +{+{+
#x
+#+#+ +s+s+ + + +
""",
    roof=False,
)

SPICE_MARKET = draw(
    "Spice market",
    """
+{+{+ +{+{+{+ +
 3 0   3 0 c
+ + + + + + + +

+ + + + + + + +
   3 R   c 0 3
+ +{+{+ +{+{+{+
   x 0     3 3
+ + + + + + + +

+ + + + + + + +
   3 3   c 3
+ +{+{+ +{+{+ +
""",
    roof=False,
)

POTTERY_YARD = draw(
    "Pottery yard",
    """
+#+#+#+#+#+ +
#x   @ @   E
+           +
#
+           +
   0 0   0 0
+           +
s  0     0
+           +
s      d   B#
+s+s+ +s+s+s+
""",
    roof=False,
)

CROOKED_ALLEY = draw(
    "Crooked alley",
    """
+#+#+s+s+ + +#+ +#+
#t      #        0#
+       +   +     +
#    E     j#     #
+#+#+#+#+ + +#+#+#+
   0        #  d  #
+#+#+#+#+   +     +
#  t    #         s
+       +   +     +
#          R#    Es
+       +   +#+#+#+
#0      s
+#+ +s+s+ + +#+ +s+
""",
    roof=False,
)

STREET_FOUNTAIN = draw(
    "Street fountain",
    """
+#+#+#+ +
#  F   0
+       +
s      j
+       +
     t
+ + + + +
""",
    roof=False,
)

THEME = Theme(
    main=(
        RIAD,
        CARAVAN_INN,
        COVERED_SOUK,
        BATHHOUSE,
        ARCHWAY_HOUSE,
        DYE_YARD,
        SPICE_MARKET,
        CROOKED_ALLEY,
    ),
    others=(
        RIAD,
        COVERED_SOUK,
        BATHHOUSE,
        ARCHWAY_HOUSE,
        BREAD_OVEN,
        WEAVING_SHOP,
        DYE_YARD,
        SPICE_MARKET,
        POTTERY_YARD,
        CROOKED_ALLEY,
        STREET_FOUNTAIN,
    ),
    where="in the medina",
    ground=DIRT,
    road=COBBLES,
    path=COBBLES,
    clutter="0R3cccJB9",
    more_places=(6, 9),
    fields=(0, 1),
    crops="0tDb",
    borders="##:",
    # These woods are stalls and carts that stand close together, as if it is market day.
    woods=(1, 2),
    trees="33cR0",
    in_woods="on market day",
)
