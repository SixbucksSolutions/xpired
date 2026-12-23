# ADR0005 · Work out sight in slices of one height

**Accepted · 2026-12-22 · Replaces [ADR0002](0002-sight-with-bit-masks.md)**

> The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in [BCP 14](https://www.rfc-editor.org/bcp/bcp14) [[RFC2119](https://www.rfc-editor.org/info/rfc2119/)] [[RFC8174](https://www.rfc-editor.org/info/rfc8174/)] when, and only when, they appear in all capitals, as shown here.

## Question

ADR0002 counts on flat ground and on levels that are exactly 8 apart. How should sight work
with hills, ditches and any number of floors, while a long battle still loads in less than
half a second?

## The rules

A line runs between the eyes of two units. Eyes are 6 above the middle of a tile.
The heights in this section are those of the first set of rules. Each battle saves its own, which
[`rules.py`](../../src/xpired/rules.py) describes.

- A sloping tile is `height + rise` high on the side it rises toward, `height` on the opposite
  side and in between on the other two. A corner belongs to the high or the low side.
- **Ground** is solid. It blocks a line that is lower than the higher of the two tiles where
  they meet.
- **Floors** above the ground are thin. A line is blocked when it goes through one, and also
  when it goes through exactly where two surfaces of the same height meet.
- A line that goes exactly through the point where two **slopes** meet is blocked when it is above one
  of them and below the other. That goes for the ground too.
- **Obstacles** block a line up to their top. One on an edge stands on the higher of the two
  surfaces of its level. Beside a hole in a floor, such as the one above some stairs, there is none.
  Then it is as high as the wall next to it: it stands at the height of the nearest tile of its level
  that does not slope. One on tiles stands on those tiles, so a log in a ditch does not stick out of
  it.
- Touching something exactly does not block.
- A line through a corner needs one of the two ways around it to be open.
- A shot follows the line of sight between its shooter and its target. A glass wall reaches from
  the surface it stands on to 8 above it, and breaks when the line goes through it there.
- At a corner, a shot takes a way around that is open and has no glass wall on it. If there is
  none, every glass wall on the open ways breaks.
- A unit can lean only into a tile that meets its own within 2.
- Units at the two ends of a ladder or stairs always see each other, even over the low wall around a
  roof. Otherwise two enemies could block each other there without either one knowing why.

A shot can have several open lines, because either of the two units can lean out. The shooter takes
the one that leaves the target the least cover, and the first of those that are equally good:

- The line between the two tiles comes first. Then the unit on the tile that is first by X, Y and
  level leans out, whichever of the two it is, and then the other one.
- A unit goes through the high obstacles around it in the order north, east, south, west. Around
  one in the north it leans west, then east. In the east it is south, then north. In the south it is
  east, then west, and in the west it is north, then south.
- Cover counts from the tile where the line starts, which can be the one the shooter leans into. It
  is what stands around the target's own tile, even if the target leans out. Only an obstacle that
  gives this cover can stop the shot or be damaged as cover.
- Distance and height count from the tile where the shooter stands.
- The chance that a player is offered, the one a bot expects and the one a shot has MUST come from
  the same function. Shots on overwatch use it too.

A grenade needs an open way to a tile that somebody on its side sees:

- It can follow any line of sight between the thrower and that tile, even one that needs leaning.
- It can also fly in an arc, from the tile where the thrower stands. It goes straight from the
  thrower's eyes to a point above the middle of the way, and straight down from there to eye height
  above the target. That point is `throw_height` above the higher of the two tiles. Whatever blocks a
  line of sight blocks an arc too, and so does a ceiling.
- That height is 24, or three storeys, which is about as high as a hand grenade really flies. With
  the reach of a frag grenade, an arc gets over a house with one floor that is up to 6 tiles deep,
  or 4 with a low wall around its roof. It gets over two floors only if the house is up to 2 deep.
- Glass on the way breaks before the grenade explodes, by the same rules as for a shot. The grenade
  takes the first way without glass, or the first one of all when there is glass on each. The lines
  of sight come first, in the order above, and the arc comes last.
- Both sides know the whole map, so the reason for refusing a throw gives nothing away.

An explosion happens in this order:

1. Obstacles take their damage, in the order of their IDs and not of the map's list. Those are the
   ones that touch a tile within `wall_blast` that is less than `blast_height` higher or lower than
   the middle. A tile on another level counts only if there is a line of sight to it. A wall in front
   of an obstacle does not protect it.
2. People within `blast` are hurt, in the order of their IDs. The height of their tile decides if they
   are in reach, by the same `blast_height`, and its level does not matter.

What still stands after the first step protects people. The line from the middle of the blast to
somebody runs between two pairs of eyes, like every line, but nobody leans. If it is blocked, that
person is safe. A low wall on level ground does not block it, and neither does a slope or a step
within `blast_height`, up to 2 tiles away. A low wall on top of a step can protect whoever is on
the other side, because seen from there it is a high one. Everything breaks before anybody is hurt,
so a wall that this blast destroys protects nobody. Whoever stands on the tile in the middle is
always hurt.

A bot expects the same, for the people its side knows about. Both sides know how much damage every
obstacle can still take, so a bot counts somebody behind a wall that would break as hurt.

Sight MUST be mutual and MUST use whole numbers only. `visible_from` and `sight_lines` MUST
agree. A level number MUST NOT be used to work out a height.

## Decision

The engine cuts the map into slices, one for every whole height. A slice is one large number
with three bits for each tile: is its west edge blocked at this height, is its north edge, and is
there a floor? Ground, walls and floors of all levels end up in the same slices.

A line passes through a few slices, and in each it can hit only certain bits. Those depend on the
way to the other tile and on the difference between the eyes, so the engine works them out once
and remembers them. The line is clear when none of its bits is set.
An arc passes through the same tiles as a straight line. Only its heights differ.

A look around asks two quick questions first. Is anything in the way at any height between the two
pairs of eyes? If not, the line is clear. Does a wall fill all of that height? Then it is blocked.
Only the other lines are followed from slice to slice.

A floor that slopes is not at one height. It has its own check, and only lines that come near one
need it. When an obstacle is destroyed, or a door opens or closes, only the lines past it are
followed again.
When a building collapses, the slices are made again from the start. That happens a few times in a
battle at most, and keeping the old answers did not load a battle any faster.

`tests/slow_sight.py` follows the rules one step at a time, using fractions and none of this.
`tests/test_sight.py` compares the two on random rough maps and on whole generated ones.

## Why

These are the times to load a battle of 20 turns in which nobody can die, on 20 maps, with the
tables already there. They were measured while the computer was busy with other work.

| Maps | Average | Longest |
| --- | --- | --- |
| Flat, before | 0.09 s | 0.15 s |
| Flat | 0.11 s | 0.17 s |
| Hills up to 12 high | 0.17 s | 0.25 s |
| Four levels | 0.15 s | 0.27 s |
| Both together | 0.22 s | 0.34 s |

The first battle after a start also has to fill the tables. On two of these maps, it took up to 0.20
seconds when flat, 0.31 with hills, 0.28 with four levels and 0.46 with both.

| Option | Why not |
| --- | --- |
| Keep the tables of ADR0002, with one for each difference in eye height | Not tried. They are quick when there are two heights, but a test map with hills had 17 of them, and one with floors as well had 33. |
| Follow every line slice by slice, without the quick questions | A little simpler, but about a tenth slower. The first battle after a start would take half a second on maps with both hills and four levels. |
| Remember how high the horizon is in every direction | Not tried. It works for solid ground, but it cannot say that a line passes below a floor. |

Another language does not have to copy the slices. The rules decide the answer, so the Rust
engine MAY follow each line directly if that is fast enough.

## When to reopen

Look at this again if units need to see much farther, if maps get much higher than four floors on
top of hills, or if something other than a door, a destroyed obstacle or a collapsed building can
change a map.
