"""The industrial park: long sheds, wide doors and the machines and stock inside them."""

from xpired.places.place import draw

WAREHOUSE = draw(
    "Warehouse",
    """
  +-+-+}>->-+w+-+-+
 .|      U U      |
  +               +
 .|  c c   c c P  |
  +               +
 .                w
  +               +
 .   P c c c   c  |
  +               +
 L|               w
  +               +
 .|  c P   c c c  |
  +               +
 .|               |
  +-+-+-+-+-+ + +-+
""",
    """
  +-+-+-+-+-+w+-+-+
 .|: : : : :      |
  +         +     +
 .|: : : : :i    c|
  +         +     +
 .|: : : : :i     w
  +         +-+(+-+
 .|: : : : :|     |
  +         +     +
 .|: : : : :w  d  w
  +         +     +
 .|: : : : :|    x|
  +         +     +
 .|: : : : :|  n n|
  +-+-+-+-+-+-+w+-+
""",
    roof=True,
)

POWER_STATION = draw(
    "Power station",
    """
          +-+w+-+-+
 . . . . .|    n x|
          +       +
 . . . . L|       }
+-+ + +-+-+}+g+g+-+
|                B|
+                 +
|  G   G   G   O  |
+  .   .   .      +
w  G   G   G      w
+                 +
}              O  |
+                 +
|    q q          |
+-+w+-+-+-+ + +-+-+
""",
    roof=True,
)

OFFICE_BLOCK = draw(
    "Office block",
    """
+-+-+w+-+w+-+w+-+-+
|  d  |x   d|  d  |
+     +     +     +
w     |     |     w
+-+-+(+-+-+(+(+-+-+
<                 <
+     > >         +
|n     U U        |
+-+(+-+-+-+<+-+(+-+
w     |. . .|     w
+     +     +     +
|d d  g. . .(  d  |
+     +     +     +
|     |L . .|  d  |
+w+-+w+     +-+-+w+
""",
    """
+-+-+w+-+w+-+w+-+-+
|  d  |d   x|d   x|
+     +     +     +
w     |     |     w
+-+-+(+-+-+(>->-+(+
w            U U  w
+                 +
|Q     : :        |
+-+(+-+-+-+w+-+(+-+
w     |. . .|     w
+     +     +     +
|d d  w. . .w  d  |
+     +     +     +
|x    |. . .|    x|
+w+-+w+     +-+-+w+
""",
    """
+-+-+w+-+w+-+w+-+-+
|x    |  d d|  Q  |
+     +     +     +
w     |     |     w
+-+-+(+-+-+(+-+-+(+
w            : :  w
+                 +
|n   n            |
+-+(+-+-+w+-+-+(+-+
w     |. . .|     w
+     +     +     +
|d d  w. . .w  d  |
+     +     +     +
|x    |. . .|    x|
+w+-+w+     +-+-+w+
""",
    roof=True,
)

MACHINE_SHOP = draw(
    "Machine shop",
    """
+-+-+w+-+-+-+-+w+
|n n       n n  |
+               +
}               }
+               +
|  q   q       P|
+       +-+ + +-+
w       w. . . .f
+       +       +
|  q   q|. . . .f
+       +       +
|B     x|L . . .f
+-+}+-+-+f+f+ +f+
""",
    roof=True,
)

LOADING_DOCK = draw(
    "Loading dock",
    """
  +-+-+w+-+-+-+
 .|x x     x x|
  +           +
 .
  +           +
 L|P     c   B|
  +-+ +-+-+ +-+
 .     P
  - - - - - - +
 .   V     V
  v v.v v v.v +
 . I V     V I
  + + + + + + +
""",
    roof=True,
)

SAWMILL = draw(
    "Sawmill",
    """
+ + + + + + + + + +
 . . . . . . . . .
+y+ +y+y+y+y+w+ +y+
                  y
+                 +
 l l l q   E E    y
+                 +

+                 +
y  E E       P    y
+y+y+y+w+ +y+y+w+y+
""",
    roof=True,
    steep=True,
)

COLD_STORE = draw(
    "Cold store",
    """
  +-+-+-+-+}+-+
 .|       (  B|
  + +-+ +-+   +
 .w |x   x|  c|
  + +     +   +
 L| |     }  P|
  + +     +   +
 .| |x P x|
  + +-+-+-+   +
 .}
  +-+-+w+-+-+-+
""",
    roof=True,
)

PUMP_HOUSE = draw(
    "Pump house",
    """
  +-+-+}+
 .|q    |
  +     +
 L|  o  w
  +     +
 .}  o  |
  +     +
 .|    q|
  +-+w+-+
""",
    roof=True,
)
