"""A Cold War submarine base inside a mountain: black water, quays, bunkers and rock pillars."""

from xpired.drawing import PAVEMENT, STREET, WATER
from xpired.places.place import draw
from xpired.places.theme import Theme

# The boat lies in the water and is the shortest way across, along a deck with little cover.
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

# The inner end of the tunnel that boats come in through, below the waterline. Rock hides the
# narrow walkways, and the only way across is behind the lock gate.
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
+ +m+m+m+ +m+ + + +
 I         I     c
+ + + + + + + +i+i+
m    [ [   [  |~ ~
+ + + + + + + + + +
m  C.C.C.C.C  |~ ~
+ + + + + + + + + +
     [   [ [  |~ ~
+ + + + + + + + + +
m  B     %    |~ ~
+ + + + + + + +i+i+
 I     P     I
+ +m+m+ +m+m+ + + +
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
 L|d  |  d   d    |
  +-+ +           +
 .}      n n   n  w
  +-+}+w+w+w+}+w+w+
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
 .|d        |I ~ ~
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
        # These need a lot of room, so they get more tries.
        CRANE_QUAY,
        SUBMARINE_DOCK,
        SUBMARINE_DOCK,
    ),
    where="on the black channel",
    in_woods="inside the mountain",
    ground=PAVEMENT,
    # The channel runs straight through the rock, with a few bridges over it.
    road=WATER,
    path=STREET,
    clutter="!!!!Ikrc%BBP",
    streets=True,
    # Launches tied up in the channel.
    parked="N",
    # Rock pillars left standing, in groups.
    woods=(1, 4),
    trees="!!!!kr",
    more_places=(2, 4),
)
