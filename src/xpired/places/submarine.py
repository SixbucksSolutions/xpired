"""A Cold War submarine base inside a mountain: black water, quays, bunkers and rock pillars."""

from xpired.drawing import PAVEMENT, STREET, WATER
from xpired.places.place import draw
from xpired.places.theme import Theme

# The boat is the open part in the middle of the water. A gangway at each end leads onto it, and the
# only other way across is around the whole dock.
SUBMARINE_DOCK = draw(
    "Submarine dock",
    """
+ + + + + + + + + +
 c I       I   P %
+i+i+ +i+i+i+ +i+i+
 ~ ~   ~ ~ ~ ~ ~ ~
+ + + + +i+i+ + + +
 ~ ~           ~ ~
+ + + + + + + + + +
 ~     C.C B     ~
+ + + + + + + + + +
 ~ ~           ~ ~
+ + + +i+i+ + + + +
 ~ ~ ~ ~ ~ ~   ~ ~
+i+i+ +i+i+i+ +i+i+

+ + + + + + + + + +
 % I   >.>   I   c
+ + + + + + + + + +
""",
    roof=False,
    yard=STREET,
)

# The wall in the middle of the water is the gate of a lock. The way across runs right beside it,
# and the only other one is around the whole place.
SEA_GATE = draw(
    "Sea gate",
    """
+ + + + + + + + + +
 ! !   q ! !     !
+ + + + + + + + + +
 !    s       s
+-+i+i+i+ +i+i+i+i+
|~ ~ ~ ~|  ~ ~ ~ ~
+ + + + + + + + + +
|~ ~ ~ ~|  ~ ~ ~ ~
+-+i+i+i+ +i+i+i+i+
 !          s
+ + + + + + + + + +
 !   ! !     G ! !
+ + + + + + + + + +
""",
    roof=False,
)

DRY_DOCK = draw(
    "Dry dock",
    """
- - - - ^ - > + + +
 I         I     c
- - - - - - - +i+i+
     [ [   [  |~ ~
- - - - - - - + + +
   C.C.C.C.C  |~ ~
< - - - - - - + + +
     [   [ [  |~ ~
- - - - - - - + + +
   B     %    |~ ~
- - - - v - - +i+i+
 I     P     I
+ + + + + + + + + +
""",
    roof=False,
    yard=STREET,
)

CONTROL_ROOM = draw(
    "Control room",
    """
  +-+w+-+-+-+}+-+-+
 .|  x|q q       q|
  +   +           +
 .|   }          x|
  +   +           +
 L|d  |  d     d  |
  +-+ +           +
 .}      n n   n  w
  +-+}+g+g+g+}+g+g+
 . . . . . . . . .
  . + . + + . . + +
 . I . P . . B I .
+i+i+i+i+ +i+i+i+i+
 ~ ~ ~ ~ . ~ ~ ~ ~
+ + + + + + + + + +
 ~ ~ ~ ~ . ~ ~ ~ ~
+i+i+i+i+ +i+i+i+i+
""",
    roof=True,
)

TORPEDO_STORE = draw(
    "Torpedo store",
    """
  +-+-+w+-+-+ + + +
 .|% %   % %|.i~ ~
  +         + + + +
 .}         }.i~ ~
  +         + + + +
 .|% %   % %|. ~ ~
  +         + + + +
 L|         w. ~ ~
  +-+}+-+w+-. + + +
 .|        d|I ~ ~
  +         + +i+i+
 .}  >.>    }. . .
  +         . +i+i+
 .|d q     x|I ~ ~
  +-+w+-+-+-+ + + +
""",
    roof=True,
)

PROPELLER_WORKSHOP = draw(
    "Propeller workshop",
    """
+-+-+w+-+-+-+w+-+-+
|q   q  |  d     x|
+       +         +
|       w         w
+       +-+(+w+-+-+
|  d        |. . L
+           + +i+i+
}  d   C.C  w. ~ ~
+           + + + +
|           }. ~ ~
+           + + + +
w  q   q   P|.i~ ~
+-+-+}+w+-+-+ + + +
""",
    roof=True,
)

BOILER_ROOM = draw(
    "Boiler room",
    """
+-+-+w+-+}+-+
|@   @     x|. .
+           + + +
|    %     B|. .
+           +-+-+
}    % %   %    |
+               +
|@   @     %    }
+-+}+-+-+       +
 . . . L|  @   @|
+i+i+ + +       +
 ~ ~ ~ .w       |
+ + + + +-+}+w+-+
""",
    roof=True,
)

CREW_QUARTERS = draw(
    "Crew quarters",
    """
  +-+w+-+-+w+-+-+
 .|u  |u   u|  u|
  +   +     +   +
 .|u  |    x|  uw
  +-+(+-+(+-+(+-+
 .}             }
  +-+(+-+(+-+(+-+
 L|x  |d    |   |
  +   +     +   +
 .|u  w    d|  u|
  +-+w+-+w+-+-+w+
""",
    roof=True,
)

BLAST_LOCK = draw(
    "Blast lock",
    """
  +-+-+-+}+-+-+
 .|I I I   I I|
  +           +
 .}           |
  +           +
 .|  B     P  |
  +           +
 .|           w
  +           +
 L|I   I I I I|
  +-+}+-+-+-+-+
""",
    roof=True,
)

BATTERY_ROOM = draw(
    "Battery room",
    """
  +-+-+w+-+-+-+
 .|G G   G G o|
  +           +
 .}           }
  +           +
 .|G     G G  |
  +   +-+-+-+}+
 L|x  |. . . .
  +   + . + + +
 .|   w. B . .
  +-+}+ + + + +
""",
    roof=True,
)

CRANE_QUAY = draw(
    "Crane quay",
    """
+ + + + + + + + +
 c c         P
+ + + + + + + + +
     I   >   I
+ + + + +.+ + + +
         >     %
+ + + + + + + + +
     I       I
+i+i+ +i+i+ + +i+
 ~ ~ ~ ~ ~   ~ ~
+ + + + + + + + +
 ~ ~ ~ ~ ~   ~ ~
+ +i+i+ +i+ +i+i+
""",
    roof=False,
)

PILLAR_CAVE = draw(
    "Pillar cave",
    """
+ + + + + + + +
 ! !     !
+ + + + + + + +
       c     !
+ + + + + + + +
 !   !   k
+ + + + + + + +
           ! !
+ + + + + + + +
 B   !       r
+ + + + + + + +
 !     r !
+ + + + + + + +
""",
    roof=False,
)

FUEL_BAY = draw(
    "Fuel bay",
    """
+m+m+m+m+ + +
mO   O  m
+       + + +
m       m  $
+       + + +
   % %
+       + + +
m       m  $
+       + + +
mO   O  m  B
+m+ +m+m+ + +
""",
    roof=False,
)

THEME = Theme(
    main=(
        SUBMARINE_DOCK,
        SEA_GATE,
        DRY_DOCK,
        CONTROL_ROOM,
        TORPEDO_STORE,
        PROPELLER_WORKSHOP,
        BOILER_ROOM,
    ),
    others=(
        TORPEDO_STORE,
        BOILER_ROOM,
        CREW_QUARTERS,
        BLAST_LOCK,
        BATTERY_ROOM,
        CRANE_QUAY,
        PILLAR_CAVE,
        FUEL_BAY,
        DRY_DOCK,
        # A place that is in this list twice is more likely to be picked.
        CRANE_QUAY,
        SUBMARINE_DOCK,
        SUBMARINE_DOCK,
    ),
    where="on the black channel",
    in_woods="inside the mountain",
    ground=PAVEMENT,
    road=WATER,
    path=STREET,
    clutter="!!!!Ikrc%BBP",
    streets=True,
    parked="N",
    # Rock pillars left standing, in groups.
    woods=(1, 4),
    trees="!!!!kr",
    more_places=(2, 4),
)
