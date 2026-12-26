# ADR0005 · Work out sight in slices of one height, in Python only

**Accepted · 2026-12-22**

This is about how the sim engine in Python works out quickly who sees whom. **If you work only in Rust, the first part of
the decision is enough for you.** The Rust one does it in the simple way.

> The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in [BCP 14](https://www.rfc-editor.org/bcp/bcp14) [[RFC2119](https://www.rfc-editor.org/info/rfc2119/)] [[RFC8174](https://www.rfc-editor.org/info/rfc8174/)] when, and only when, they appear in all capitals, as shown here.

## Question

Somebody sees somebody else when nothing is in the way of a straight line between their eyes. Such a line is called a
**line of sight**. (People can also [lean around a corner](../rules.md#leaning). Then the line starts one tile beside them, and
everything here is the same.) It can pass above a low wall, below the upper floor of a house or through a window, so it matters how high it is
at every point. [The rules](../rules.md#sight) say exactly what is in the way.

Whenever a unit takes a step, it looks around: there is one line to every tile near enough, which is a few hundred. When
somebody loads a battle, the sim engine plays every order again, and so every look too. The longest battle that the rules
allow has to load in less than half a second. How can we work out so many lines in that time?

## Decision

**The sim engine in Rust follows each line from tile to tile,** just as the rules describe it. At each border between two
tiles, it asks whether the ground or a wall there reaches up to the line. Inside each tile, it asks whether the line goes
through a floor. It remembers what each unit sees, and throws all of that away when anything on the map changes. Rust is
fast enough for that.

**The one in Python would be too slow that way.** The browser game runs on it for now, so players wait for it. In an early
version, one look around took 3.1 milliseconds when it followed each line, and 0.7 when it used large numbers whose digits
stand for the map. So Python does that, and it is what the rest of this page is about.

**It stays that way when the web page is gone,** although no player waits for Python then. There are two reasons. Python
[changes only when its job as a witness requires it](0003-python-engine-as-witness.md#decision), and this does not. And the
comparison of the two sim engines is quicker with it: when we tried to follow each line in Python, a battle between bots took
about 8 times as long.

> **Note, December 26, 2026:** The web page is gone. So nobody waits for Python any more, and no test measures how long it takes to load a battle there.

### The idea

Take a sharp knife and cut the map into thin, level slices, one for every whole height, like a cake. A line of sight that
climbs passes through a few of them, one after the other. For each slice, one question is left: does the line run into
anything in there? A slice is thick enough for this to work: walls and floors begin and end at whole heights, so whatever is in the
way at 5 is also in the way at 5.3.

**A slice is one very large number.** Each tile has three digits in it, each of them 0 or 1:

- Is its west edge blocked at this height?
- Is its north edge blocked? The other two edges are the west edge of the tile to the east, and the north edge of the
  tile to the south. So nothing is left out.
- Is there a floor at this height?

**A line is such a number too,** with a 1 for everything that it crosses in that slice. Now `slice & line` has a 1 only
where the line crosses something that is really there. If the result is 0, nothing is in the way. So Python needs one such operation
for each slice that the line passes through, and not one for each wall.

In a hallway from west to east, with one digit for the west edge of each tile, it looks like this. Somebody on tile 3 looks
at somebody on tile 7:

```text
Tile                                0 1 2 3 4 5 6 7
Is there a wall?      (the slice)   0 0 1 0 0 1 0 0
Does the line cross?  (the line)    0 0 0 0 1 1 1 1
Both?                 (&)           0 0 0 0 0 1 0 0     Not 0, so the wall at 5 is in the way
```

**The top of [`sight.py`](../../src/xpired/sight.py) explains this in four small steps, and starts from zero.** Read that
next. The rest of this page is only what we decided.

### What we decided about it

- **Ground, walls and floors of all levels are in the same slices.** So a hill or a third floor needs no code of its own.
- **The number for a line is worked out once and remembered.** It depends only on how far the other tile is to the east and
  south, and on how much higher or lower the other pair of eyes is. It does not matter where on the map the line starts, because
  Python moves the slice and not the line: it shifts all digits of the slice, until the tile of the unit is at the place 0. That is
  one operation too.
- **A grenade that is thrown in an arc works the same way.** It passes through the same tiles, and only through other
  slices, because it goes up and comes down again.
- **Two quick questions come first,** when a unit looks around. For them, all slices between the two pairs of eyes are put
  together into two numbers. One has a 1 for whatever is in the way in **at least one** of them (`|`), and the other for whatever is in
  the way in **all** of them (`&`). If the line crosses nothing of the first number, it is clear. If it crosses something of the second
  one, such as a high wall, it is blocked. That settles 85 of 100 lines, and only the others are followed from slice to slice.
- **A floor that slopes,** such as a hill or some stairs, **is at no single height,** so it does not fit into a slice. It has a check of its own, which
  compares the line and the floor where the line enters the tile and where it leaves.
- **When an obstacle breaks or a door moves, only some lines are followed again:** those that cross an edge where something
  changed. When a building collapses, everything starts over.

### How we know that it is right

Clever code goes wrong in clever ways. So a third program, [`slow_sight.py`](../../tests/slow_sight.py), follows the rules
one step at a time, with none of these tricks. It may calculate with exact fractions, because it is only a test and may be
slow. `tests/compare_engines.py` asks both sim engines and `slow_sight.py` the same questions, and they have to agree. It
also counts how often each rule about sight decided something, and fails when one never did, because then nobody checked
that rule.

In `sight.py`, there are two ways to ask who sees whom. `visible_from` lists all tiles that a unit sees, with the quick
questions. `sight_lines` looks at one pair of tiles, without them. They MUST agree, and the same comparison checks that.

## Why

| Option | Why not |
| --- | --- |
| Follow every line slice by slice in Python, without the two quick questions | A little simpler, but about a tenth slower. To follow a line is quick too, with these numbers. |
| For each direction, remember how high up the view is blocked so far, and compare each tile farther away with that, as when you look at hills one behind the other | Not tried. It works for solid ground, but it cannot say that a line passes below a floor. |
| Shadowcasting. Many games use it: it goes outward from the unit, and every wall throws a shadow in which nothing is seen. | Sometimes A sees B while B does not see A, and that is not fair. [One comparison](https://www.roguebasin.com/index.php/Comparative_study_of_field_of_view_algorithms_for_2D_grid_based_worlds) found this on 7 percent of the tiles outdoors. |
| What Unreal or Unity have for this | They look at the shapes of the 3D objects, and calculate with rounded fractions. So a prettier wall could change who gets shot. |

## When to reopen

- If farther sight or higher maps make the longest battle take half a second to load. `check.py` notices that. For Python, this
  matters only as long as the browser game runs on it.
- If something new can change a map, apart from a door, an obstacle that is destroyed and a building that collapses.
  Python follows only some lines again after a change, and knows only about these three.
