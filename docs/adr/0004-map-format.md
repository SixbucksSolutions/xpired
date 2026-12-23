# ADR0004 · Describe a map as surfaces, obstacles, links and structures

**Accepted · 2026-12-22**

> The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in [BCP 14](https://www.rfc-editor.org/bcp/bcp14) [[RFC2119](https://www.rfc-editor.org/info/rfc2119/)] [[RFC8174](https://www.rfc-editor.org/info/rfc8174/)] when, and only when, they appear in all capitals, as shown here.

## Question

What does a map have to say, so that hills, ditches, tall buildings, trucks and burning
ground fit into it without a new trick for each?

## Decision

[`map_data.py`](../../src/xpired/map_data.py) describes a map with four kinds of things:

- **Levels** are surfaces, counted from the ground up. Each has rows of letters for what its
  tiles are made of and rows of numbers for how high they are. Tiles that slope are listed
  separately.
- **Obstacles** stand on one or more tiles, or on the edge between two. The engine works out
  which edges they block.
- **Links** are ladders and stairs, each with its own cost.
- **Structures** list the tiles, obstacles and links that belong to a building, and say which
  obstacles carry it and how many of those have to be left.

These rules go with it:

- A tile MUST NOT know which obstacles, links or structures it belongs to. They know their
  tiles, so any of them can disappear without a change to the tiles.
- Rules MUST read the answers a terrain type or an obstacle gives, and MUST NOT check its
  name or letter.
- Movement, sight and cover MUST NOT read structures. A building that collapses changes the tiles,
  obstacles and links, and they read those.
- A level MUST NOT be used to work out how high a tile is.
- `glass` says that an obstacle has glass in it, as a window has above its low wall. With a height
  of 0, there is nothing but glass. Then the cover MUST be 0, and every shot that goes through it
  breaks it, whatever the shot's result. A wire fence also has a height of 0, but bullets pass
  through it, so the rules need a field that tells the two apart.

A door is an obstacle on an edge that opens. `starts_open` says whether it is open when a
battle starts, and is null for everything that is not a door. The other fields describe the
door while it is closed: people can cross it, and a solid one is as high as a wall. An open
door blocks nothing, but it is still there, so it can be closed again or destroyed. Which
doors are open during a battle belongs to the state of the battle and not to the map.

A door swings through one of the two tiles beside it, and `swings_into` says which. It is null for
everything that is not a door. A door MUST NOT open or close while somebody other than its user,
or anything that keeps people off the tile, is there. In drawings, a door swings into the smaller
of the two rooms it is between, counting the tiles under a roof that people can reach without going
through a wall or a door. Outdoors counts as larger than any room, so a door in an outer wall swings
into the building. When both sides are equally large, or belong to the same room, it swings to the
south or east. A door MUST NOT be a support of its building.

`grid.py` puts the separate lists together into one answer for each tile and each edge.
`paths.py` answers questions about movement and `sight.py` about sight.

## Why

The first maps left things out instead of describing them. Water was a tile that did not
exist, a creek was flat ground between low walls, every map had exactly two levels, and every
indoor tile had a roof over it. That was enough to start with, but the wave 2 engine should
not have to copy it.

A new kind of ground or obstacle is now a new row in a table. The price is a longer
recording, because every tile has a height.

| Option | Why not |
| --- | --- |
| A tile that holds everything about it | A building or a truck would be spread over many tiles, and removing it would mean changing all of them. |
| Free shapes made of lines and corners | Movement, cover and sight all count in tiles, and whole numbers would be hard to keep. |
| Blocks stacked in three directions | It would also allow caves and natural bridges, which no map needs yet, for many times the tiles. |

## When to reopen

Look at this again when a map needs ground on top of ground, such as a natural bridge or a
cave.
