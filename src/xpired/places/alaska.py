"""An antenna station in Alaska: a grid of masts with long lanes, in the middle of thick forest."""

from xpired.drawing import DEEP_SNOW, DIRT, SNOW, TRACK
from xpired.places.place import draw
from xpired.places.theme import Theme

MAST_FIELD = draw(
    "Mast field",
    """
+ + + + + + + + + +
 4   4   4   4   4
+ + + + + + + + + +

+ + + + + + + + + +
 4 G 4   4   4   4
+ + + + + + + + + +

+ + + + + + + + + +
 4   4   4   4 G 4
+ + + + + + + + + +
     G
+ + + + + + + + + +
 4   4   4 G 4   4
+ + + + + + + + + +
             G
+ + + + + + + + + +
 4   4   4   4   4
+ + + + + + + + + +
""",
    roof=False,
    yard=DIRT,
)

TRANSMITTER_HALL = draw(
    "Transmitter hall",
    """
  +-+-+-+-+-+-+-+-+
 .|               |
  +               +
 .|  q q q   q q  |
  +               +
 .}               }
  +               +
 L|  q q   q q    |
  +               +
 .|n         d   x|
  +-.-+ + +-.-.-+-+
 . . G . . . % % .
  + + + + + + + + +
""",
    roof=True,
    yard=DIRT,
)

CONTROL_BUILDING = draw(
    "Control building",
    """
+-+w+w+w+-+
|  d d d  |. . .
+         + .
w         w. v .
+         +
|  d d n  |L . .
+y+y+ +y+y+-+w+-+
}               |
+ +y+y+ +y+y+(+y+
|x  y  Q  y    x|
+   +     +     +
|x  (  d  y  d  }
+   +     +     +
|   y     y     w
+w+-+-+<+-+w+-+-+
""",
    roof=True,
    yard=DIRT,
)

GENERATOR_HALL = draw(
    "Generator hall",
    """
+-+w+-+-+w+-+
|          B|. . .
+           + .m+m+
w  G   G    |. O .m
+           +
}           }. . .
+           + .
w  G   G    |. O .m
+           + +m+m+
|x     @   q|L . .
+-+-+}+-+-+-+
""",
    roof=True,
    yard=DIRT,
)

RADAR_DOME = draw(
    "Radar dome",
    """
    +-+w+-+
 . .|     |. .
  +-+     +-+
 .|      x  |.
+-+         +-+
|      q      }
+             +
w    q I q    w
+             +
}      q      |
+-+         +-+
 .|  d      |.
  +-+     +-+
 . .|     |. .
    +-+}+-+
""",
    roof=True,
    steep=True,
)

STATION_LODGE = draw(
    "Station lodge",
    """
  +-+w+w+-+w+w+-+
 .|u  yu  yu    |.
  +   +   +     +
 .|   y   yu   x|.
+-+y+(+y+(+y+(+y+(+
|                 |
+(+y^ +y+y+y+ +y+-+
 .|  U          w.
  + ^           +
 .w  U d   d    |.
  +             +
 .|Q       n n ?|.
  +-+w+<+w+-+-+-+
""",
    """
  +-+w+w+-+w+w+-+
 .|u  yu  yu   x|.
  +   +   +     +
 .|   y   y     |.
  +y+(+y+(+y+(+y+
 .|             |.
  +   +y+y+y+ +y+
 .|  :y         w.
  +   +         +
 .w  :y  d     d|.
  +   +         +
 .|   y    Q   n|.
  +-+w+-+-+w+-+-+
""",
    roof=True,
    steep=True,
)

LOG_CABIN = draw(
    "Log cabin",
    """
  +-+w+-+-+ + +
 .|u     ?|. .
  +       + .
 .w       |. c
  +       +
 .|  d    (. .
  +       + .
 .|x      w. E
  +-+(+-+-+ .
 .i. . . .i. 2
  +i+i+ +i+
""",
    roof=True,
    steep=True,
)

RECEIVER_HUT = draw(
    "Receiver hut",
    """
.     .     .
 4 . . t . . 4
    +-+w+-+
 . .|x   n|. .
.   +     +
 t .}     |. .
    +     + .
 . .w  d x|. G
.   +-+ +-. .
 4 . . . . t 4
+ + + + + + + +
""",
    roof=True,
    steep=True,
)

MAST_ROW = draw(
    "Mast row",
    """
+ + + + + + + + + +
 4   4   4   4   4
+ + + + + + + + + +

+ + + + + + + + + +
   % % % C     G
+ + + + + + + + + +

+ + + + + + + + + +
 4   4   4   4   4
+ + + + + + + + + +
""",
    roof=False,
    yard=DIRT,
)

STATION_GATE = draw(
    "Station gate",
    """
+ + + + + + + + + +
   k     k
+ + +s+s+ + + + + +

+*+*+*+i+ +*+*+*+*+
     C       V
+ + + + +s+s+ + + +
   P
+ + + + + + + + + +
""",
    roof=False,
)

WOOD_LOT = draw(
    "Wood lot",
    """
+ + + + + + + + +
 t   t     t t
+ + + + + + + + +
       t     t t
+ + + + + + + + +
 t t       t
+ + + + + + + + +
 t     E R     t
+ + + + + + + + +
               t
+ + + + + + + + +
 t   t l   t
+ + + + + + + + +
 t t     t t   t
+ + + + + + + + +
""",
    roof=False,
    yard=DEEP_SNOW,
)

BEAVER_POND = draw(
    "Beaver pond",
    """
+ + + + + + + + +
   t         t
+ + + + + + + + +
     ~ ~ ~
+ + + + + + + + +
 b ~ ~ ~ ~ ~
+ + + + + + + + +
   ~ ~ E ~ ~ l
+ + + + + + + + +
     ~ ~ ~ ~ l
+ + + + + + + + +
 t         l   N
+ + + + + + + + +
""",
    roof=False,
)

THEME = Theme(
    # A place that is there twice is twice as likely, so that most maps have masts.
    main=(
        MAST_FIELD,
        MAST_FIELD,
        TRANSMITTER_HALL,
        CONTROL_BUILDING,
        GENERATOR_HALL,
        RADAR_DOME,
        STATION_LODGE,
        MAST_ROW,
    ),
    others=(
        MAST_FIELD,
        MAST_ROW,
        MAST_ROW,
        TRANSMITTER_HALL,
        CONTROL_BUILDING,
        RADAR_DOME,
        LOG_CABIN,
        RECEIVER_HUT,
        STATION_GATE,
        WOOD_LOT,
        BEAVER_POND,
    ),
    where="in the spruce forest",
    by_stream="by the salmon stream",
    by_creek="by the icy creek",
    ground=SNOW,
    road=DIRT,
    path=TRACK,
    clutter="ttttb^lk",
    more_places=(2, 4),
    woods=(6, 9),
    water=20,
    trees="ttttttb^l",
)
