"""The public buildings of a small town, from a post office to a town hall."""

from xpired.places.place import draw

SCHOOL = draw(
    "School",
    """
+-+w+-+<+-+-+-+w+-+
w                 w
+-+(+-+-+-+<+-+(+-+
w     |L . .|x    w
+     +     +     +
|d   d|. . .|  d d|
+     +     +     +
w     w. . .w     (
+     +     +     +
|d   d|. . .|d d  |
+     +     +     +
|     |. . .|     |
+-+(+-+s+ +s+-+w+-+
""",
    roof=True,
)

LIBRARY = draw(
    "Library",
    """
+-+w+-+-+w+-+-+
w             |
+             +
|  x x   x x  |
+             +
w             <
+             +
|  x x x   x  |
+             +
w             w
+-+-+         +
 . L|Q d   n  |
    +         +
 . .<      n  w
    +-+w+-+-+-+
""",
    roof=True,
)

CLINIC = draw(
    "Clinic",
    """
    +-+w+-+w+-+w+-+
 . .|   |u  |u   u|
    +   +   +     +
 I  |  n|         w
    +   +(+-+-+(+-+
 V                <
    +   +-+(+-+-+(+
 I  w   |     |   w
  +-+   +     +   +
 . L|j  |u   u|x x|
    +-+w+-+w+-+-+-+
""",
    roof=True,
)

FIRE_STATION = draw(
    "Fire station",
    """
+-+w+(+w+-+
|x       c|. . .
+         +
w         |L . .
+         +-+w+-+
|  V   V  |u   u|
+  .   .  +     +
|  V   V  (     w
+         +-+-+(+
w         |  d  <
+         +     +
|              Q|
+ + +-+ + +-+w+-+
""",
    roof=True,
)

POST_OFFICE = draw(
    "Post office",
    """
  +-+(+-+-+
 .|c     x|
  +       +
 .w    d  |
  +       +
 .|n n n  |
  +       +
 L|       w
  +       +
 .w      j|
  +<+-+w+-+
""",
    roof=True,
)

TRAIN_STATION = draw(
    "Train station",
    """
  +-+w+-+<+-+w+-+
 .|x  |     |  c|.
  +   +     +   +
 .(   w  j      |.
  +-+g+<+-+g+-+(+
 I j     I   j   I
< - - - - - - - > +
 . . . . . . . . .
+ + + + + + + + + +
""",
    roof=True,
    steep=True,
)

TOWN_HALL = draw(
    "Town hall",
    """
+-+w+-+w+-+w+-+w+-+
|x  |         |  x|
+   +         +   +
w   (  d d d  (   w
+   +         +   +
|  d|         |d  |
+ +-+-+ +-+ +-+-+ +
|   |j       j|  Q|
+   +         +   +
(   (    M    (   w
+   +         +   +
|  x|         |x  |
+-+-+w+-+)+-+w+-+-+
 L I   I   I   I .
  + + + + + + + +
""",
    roof=True,
)

POLICE_STATION = draw(
    "Police station",
    """
+-+w+-+w+-+}+-+-+
|u  |u  |u  |x x|
+   +   +   +   +
|   |   |   |   w
+]+}+]+}+}+]+(+-+
w               }
+           +-+ +
|  d d      |d  |
+           +   +
w           w   w
+         +-+-+-+
|n n n    |L . .f
+         +     +
|j        <. . .f
+-+<+-+w+-+f+ +f+
""",
    roof=True,
)
