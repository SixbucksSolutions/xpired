# ADR0004 · Describe a map as tiles, obstacles, links and structures

**Accepted · 2026-12-22**

> The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in [BCP 14](https://www.rfc-editor.org/bcp/bcp14) [[RFC2119](https://www.rfc-editor.org/info/rfc2119/)] [[RFC8174](https://www.rfc-editor.org/info/rfc8174/)] when, and only when, they appear in all capitals, as shown here.

## Question

What does a map have to say, so that hills, ditches, tall buildings, trucks and burning
ground fit into it without a new trick for each?

## Decision

[`map_data.py`](../../src/xpired/map_data.py) describes a map with four kinds of things:

- **Tiles** are places to stand on or look at. They are all in one table, and each has a position,
  the letter of its terrain, a height and a slope.
- **Obstacles** stand on one or more tiles, or on the edge between two. The sim engine works out
  which edges they block.
- **Links** are ladders and stairs, each with its own cost.
- **Structures** list the tiles, obstacles and links that belong to a building, and say which
  obstacles carry it and how many of those have to be left.

A tile is saved as a short row: `[x, y, level, terrain, height, up, rise]`. The height is that of
its low side, and it rises by `rise` toward the direction `up`. A tile that does not slope has a
rise of 0. The table is sparse: where there is nothing, such as the air beside a roof or a hole in
a floor, there is no tile. Several tiles can share X and Y, one on each level. The level says which
surface a tile belongs to, counted from the ground up, and the height says how high it is. How many
levels a map has follows from its tiles.

These rules go with it:

- Two tiles MUST NOT have the same position. A tile MUST be inside the map, and its letter MUST be
  in the map's list of terrain types. Both sim engines refuse a map that breaks this.
- The map generator MUST list tiles by level, then Y, then X, so that the same map is always saved
  as the same text. Rules MUST NOT depend on that order.
- A tile MUST NOT know which obstacles, links or structures it belongs to. They know their
  tiles, so an obstacle or a link can disappear without a change to the tiles.
- Rules MUST read the answers a terrain type or an obstacle gives, and MUST NOT check its
  name or letter.
- Movement, sight and cover MUST NOT read structures. A building that collapses changes the tiles,
  obstacles and links, and they read those.
- A rule MUST NOT use a level to work out how high a tile is. Only the map generator may.
- `glass` says that an obstacle has glass in it, as a window has above its low wall. With a height
  of 0, there is nothing but glass. Then the map generator MUST set its cover to 0, and every shot that goes
  through it breaks it, whatever the shot's result. A wire fence also has a height of 0, but bullets pass
  through it, so the rules need a field that tells the two apart.

A door is an obstacle on an edge that opens. `starts_open` says whether it is open when a
battle starts, and is null for everything that is not a door. The other fields describe the
door while it is closed: people can cross it, and a solid one is as high as a wall. An open
door blocks nothing, but it is still there, so it can be closed again or destroyed. Which
doors are open during a battle belongs to the state of the battle and not to the map.

A door swings through one of the two tiles beside it, and `swings_into` says which. It is null for
everything that is not a door. [The rules](../rules.md#doors) say what can be in its way. In drawings, a
door swings into the smaller of the two rooms it is between. A room is all tiles under a roof that
connect without anything on the edges between them, so a railing or an open door ends it too. Outdoors
counts as larger than any room, so a door in an outer wall swings into the building. When both sides
are equally large, or belong to the same room, it swings to the south or east. A door MUST NOT be a
support of its building.

The sim engines and the viewer look tiles up by position in the same table. Drawings of places stay
drawings, because people read and change them.

| What | Python | Rust |
| --- | --- | --- |
| Turns drawings into tiles | `drawing.py` | `to_map.rs` |
| Keeps the current state of a map, and works out what is on each edge | `grid.py` | `battle/terrain_grid.rs` |
| Answers questions about movement | `paths.py` | `paths.rs` |
| Answers questions about sight | `sight.py` | `sight.rs` |

## Why

The first maps left things out instead of describing them. Water was a tile that did not
exist, a creek was flat ground between low walls, every map had exactly two levels, and every
indoor tile had a roof over it. That was enough to start with, but every new kind of ground needed
a trick of its own, and a second sim engine would have had to copy them all.

A new kind of ground or obstacle is now a new row in a table. The price is a longer
recording: the tiles of a map take about 11 KB of its 43 KB.

| Option | Why not |
| --- | --- |
| A tile that also holds what stands on it | A building or a truck would be spread over many tiles, and removing it would mean changing all of them. |
| Rows of letters and heights for each level, and a list of slopes | They take a third of the space, but everybody who reads a map has to put its tiles together first. |
| Free shapes made of lines and corners | Movement, cover and sight all count in tiles, and whole numbers would be hard to keep. |
| Blocks stacked in three directions | It would also allow caves and natural bridges, which no map needs yet, for many times the tiles. |

## When to reopen

Look at this again when a map needs ground on top of ground, such as a natural bridge or a
cave.
