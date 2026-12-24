# ADR0005 · Work out sight in slices of one height, in Python only

**Accepted · 2026-12-22**

> The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in [BCP 14](https://www.rfc-editor.org/bcp/bcp14) [[RFC2119](https://www.rfc-editor.org/info/rfc2119/)] [[RFC8174](https://www.rfc-editor.org/info/rfc8174/)] when, and only when, they appear in all capitals, as shown here.

## Question

[The rules](../rules.md#sight) say who sees whom, with hills, ditches and any number of floors. How can a sim
engine work that out, while the longest battle that the rules allow loads in less than half a second?

## Decision

**The one in Rust follows each line from tile to tile,** just as the rules describe it. It keeps what each unit
sees, and throws all of that away when anything on the map changes.

**The one in Python is too slow for that.** It cuts the map into slices, one for every whole height.

- A slice is one large number with three bits for each tile: is its west edge blocked at this height, is its
  north edge, and is there a floor? Ground, walls and floors of all levels end up in the same slices.
- A line passes through a few slices, and in each it can hit only certain bits. Those depend on the way to the
  other tile and on the difference between the eyes, so they are worked out once and remembered. The line is
  clear when none of its bits is set. An arc works the same way, with other heights.
- A look around asks two quick questions first. Is nothing in the way at any height between the two pairs of
  eyes? Then the line is clear. Does a wall fill all of that height? Then it is blocked. Only the other lines
  are followed from slice to slice.
- A floor that slopes is not at one height, so it has a check of its own.
- When an obstacle breaks or a door moves, only the lines past it are followed again. When a building
  collapses, everything starts over.

`tests/slow_sight.py` follows the rules one step at a time, using fractions and none of this. It is the witness
for both: `tests/compare_engines.py` asks all three the same questions, and fails when a rule about sight never
decided anything. `visible_from` and `sight_lines` work in different ways, and MUST agree.

## Why

| Option | Why not |
| --- | --- |
| Follow every line slice by slice in Python, without the quick questions | A little simpler, but about a tenth slower. |
| Remember how high the horizon is in every direction | Not tried. It works for solid ground, but it cannot say that a line passes below a floor. |
| Shadowcasting | Sight is not mutual. [One comparison](https://www.roguebasin.com/index.php/Comparative_study_of_field_of_view_algorithms_for_2D_grid_based_worlds) found that error on 7 percent of the tiles outdoors. |
| The sight checks of Unreal or Unity | They use the shapes of 3D models and fractions, so a new model could change who gets shot. |

## When to reopen

Look at this again if farther sight or higher maps make the longest battle take half a second to load, which
`check.py` notices, or if something other than a door, a destroyed obstacle or a collapsed building can change a map.
