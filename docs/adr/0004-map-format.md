# ADR0004 · Describe a map as tiles, obstacles, links and buildings

**Accepted · 2026-12-22**

> The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in [BCP 14](https://www.rfc-editor.org/bcp/bcp14) [[RFC2119](https://www.rfc-editor.org/info/rfc2119/)] [[RFC8174](https://www.rfc-editor.org/info/rfc8174/)] when, and only when, they appear in all capitals, as shown here.

## Question

How should a map be written down, so that hills, water, several floors and whatever we think of later fit into it?

The first maps could not do that. They left things out instead of describing them: water was a tile that did not exist, a
creek was flat ground between low walls, every map had exactly two levels, and every tile indoors had a roof over it. That
was enough to start with. But every new kind of ground needed a trick of its own, and the second sim engine would have had
to copy them all.

## Decision

A map is a list of four kinds of things. They are described in [`map_data.py`](../../src/xpired/map_data.py) and
[`map_data.rs`](../../engine/src/map_data.rs), and both read and write the same JSON.

- **Tiles** are squares to stand on, or to look at, such as water. All of them are in one table.
- **Obstacles** are things in the way. A crate stands on a tile and a truck on several. A wall, a fence or a door stands on
  the edge between two tiles.
- **Links** are ladders and stairs, each with what it costs to use it.
- **Buildings** each list the tiles, obstacles and links that belong to them. A building also says which obstacles carry it, which
  we call its [**supports**](../glossary.md#support), and how many of those have to be left. With fewer, it collapses. The code still
  calls a building `Structure`, and the JSON has them under `structures`. Both are older than the word that we use now.

### An example

This is a map of 5 by 1 tiles, seen from the side. X grows to the east. The hut also has walls at its back and front, and a low
wall around its roof, which are left out here.

```text
height 8                            _____________     The roof: level 1
                                   D             |
                                   D             |    D is the door. It stands on the edge
height 4    ______                 D             |    between the tiles 2 and 3, and is as
                  \                D             |    high as a wall.
                    \              D             |
height 0              \____________D_____________|
              x=0     x=1    x=2     x=3    x=4
```

These are its tiles, each as `[x, y, level, terrain, height, up, rise]`:

```text
[0, 0, 0, ".", 4, 0, 0]     Grass on a hill
[1, 0, 0, ".", 0, 3, 4]     Grass that slopes: from 0 in the east up to 4 in the west
[2, 0, 0, ".", 0, 0, 0]     Grass
[3, 0, 0, "_", 0, 0, 0]     The floor of the hut
[4, 0, 0, "_", 0, 0, 0]
[3, 0, 1, "^", 8, 0, 0]     The roof, on level 1
[4, 0, 1, "^", 8, 0, 0]
```

- **`terrain`** is one letter for what the tile is made of. The map has a list that says what each letter means: its name,
  whether people can stand on it, and what it adds to the cost of a step.
- **`height`** is how high the tile is on its low side. A storey of a building is 8 high, and a low wall 4.
- **`up` and `rise`** are for slopes. `up` is the direction in which the tile goes up: 0 for north, 1 for east, 2 for south
  and 3 for west. `rise` is by how much, and it is 0 for a level tile.
- **`level`** counts surfaces from the ground up, wherever several are above each other. It does not say how high they are.
  Here the hill and the grass below it are both on level 0, although one is 4 higher. The roof is on level 1.

Where there is nothing, such as the air beside the roof or a hole in a floor, there is no tile. How many levels a map has
follows from its tiles.

And this is the door:

```json
{"id": 3, "kind": "wooden door", "height": 8, "crossable": true, "cover": 40, "hp": 4,
 "toughness": 0, "glass": false, "starts_open": false, "swings_into": [3, 0, 0],
 "tiles": [], "edge": [3, 0, 0, 0]}
```

- `height` is how high up it **blocks sight**, and not how tall it is. So something that people see through has 0.
- `cover` is what it takes off the chance to hit somebody behind it, in percent.
- `hp` is how much damage it can take. `toughness` says what can damage it at all: 0 for anything, 1 for explosions only, and 2 for
  nothing.
- `tiles` is empty, because a door stands on an edge. A crate has its tiles there, and no edge.

Its edge `[3, 0, 0, 0]` is the west side of the tile at X 3 and Y 0 on level 0. The last number is 0 for the west side of a
tile, and 1 for its north side. The other two sides need no number, because the east side of one tile is the west side of the
next. At the end of the map, there is no next tile, and we write the edge as if there were one: the wall in the east of the hut is
at `[5, 0, 0, 0]`.

The hut is a building. The wall and door numbers in it are the IDs of the obstacles. It has five walls on the ground that carry it,
and collapses when fewer than three are left:

```json
{"name": "Hut", "tiles": [[3, 0, 0], [4, 0, 0], [3, 0, 1], [4, 0, 1]],
 "obstacles": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12], "links": [], "supports": [1, 2, 4, 5, 6], "needs": 3}
```

A ladder from the grass to that roof would be a link, with the tiles at its two ends and what it costs:

```json
{"a": [2, 0, 0], "b": [3, 0, 1], "kind": "ladder", "cost": 4}
```

### Rules for everybody who writes a map

- Two tiles MUST NOT have the same position. A tile MUST be inside the map, and its letter MUST be
  in the map's list. Both sim engines refuse a map that breaks this.
- The map generator MUST list tiles by level, then Y, then X, so that the same map is always saved
  as the same text. Rules MUST NOT depend on that order, because a map from somebody else may have another one.
- A tile MUST NOT know which obstacles, links or buildings it belongs to. They know their
  tiles, so an obstacle or a link can disappear without a change to the tiles.

### Rules for everybody who writes a rule of the game

- **Ask what something does, and not what it is called.** A rule MUST read the fields of a terrain or an obstacle, and
  MUST NOT check its name or letter. So a new kind of wall works at once, without a change to any rule:

  ```python
  if obstacle.crossable:          # Good
  if obstacle.kind == "fence":    # Bad: what about a hedge?
  ```

- A rule MUST NOT use a level to work out how high a tile is, because a hill on level 0 can be higher than a roof on
  level 1. `height` says it. Only the map generator may, because it decides how high its storeys are.
- Movement, sight and cover MUST NOT read `structures`, the map's list of buildings. When a building collapses,
  its tiles, obstacles and links change, and they read those. So they need to know nothing about the building.

### Glass

| | `height` | `glass` | `cover` | What a shot does to it |
| --- | --- | --- | --- | --- |
| Window: a low wall with glass above | 4, the low wall | `true` | 20 | Goes through the opening. The glass is only there to look at. |
| Glass wall, from the floor to the ceiling | 0, because everybody sees through all of it | `true` | 0, so it protects nobody | Every shot through it breaks it, whether it hits anybody or not |
| Wire fence | 0 | `false` | 10 | Goes through without breaking it. The fence can still be damaged as [cover](../rules.md#rolls-and-damage) of the target, like a hedge. |

The glass wall and the fence have the same height, so `glass` is what tells them apart. Whatever has `glass` and a height of 0
MUST get a cover of 0 from the map generator.

### Doors

A door is an obstacle on an edge that opens. Its fields describe it while it is closed. `crossable` is true then, because somebody
who walks through a closed door opens it on the way.

- `starts_open` says whether it is open when a battle starts. It is `null` for everything that is not a door. Which doors are
  open later belongs to [the state of the battle](../architecture.md#what-is-inside-a-battle) and not to the map.
- An open door blocks nothing, but it is still there, so it can be closed again or destroyed.
- `swings_into` is the position of the tile through which it swings, on one of its two sides. It is `null` for
  everything that is not a door. [The rules](../rules.md#doors) say what can be in its way.
- A door MUST NOT be a support of its building.

**Which side does the generator choose?** The smaller of the two rooms that the door is between:

- A room is all tiles under a roof that are connected without anything on the edges between them. So a wall ends it, and a
  railing or an open door does too.
- Outdoors counts as larger than any room. So a door in an outer wall swings into the building, as in the example.
- When both sides are equally large, or belong to the same room, it swings to the south or east.

### Where to find it in the code

People draw the places of our maps, such as a farmhouse, as small pictures made of letters
([`farm.py`](../../src/xpired/places/farm.py) has some). They stay drawings, because people can read and change
those. The map generator turns them into tiles.

| What | In [`src/xpired`](../../src/xpired) | In [`engine/src`](../../engine/src) |
| --- | --- | --- |
| Describes the four kinds of things | `map_data.py` | `map_data.rs` |
| Turns drawings into a map | `drawing.py` | `to_map.rs` |
| Keeps the current state of a map, and works out what is on each edge | `grid.py` | `battle/terrain_grid.rs` |
| Answers questions about movement | `paths.py` | `paths.rs` |
| Answers questions about sight | `sight.py` | `sight.rs` |

## Why

A new kind of ground or obstacle is now a new row in a table, and nobody has to touch a rule for it. The price is a longer
recording: the tiles of a map take about 11 KB of its 43 KB.

| Option | Why not |
| --- | --- |
| A tile that also holds what stands on it | A building or a truck would be spread over many tiles, and removing it would mean changing all of them. |
| Rows of letters, as in the drawings, with rows of digits for the heights and a list of slopes | They take a third of the space, but everybody who reads a map has to put its tiles together first. |
| Free shapes made of lines and corners | Movement, cover and sight all count in tiles. And where two slanted lines cross is seldom a whole number, which [our rules need](0007-rust-for-the-wave-2-engine.md#what-follows-for-our-code). |
| Blocks stacked in three directions, as in Minecraft | It would also allow caves and natural bridges, which no map needs yet, for many times the tiles. |

## When to reopen

Look at this again when a map needs ground on top of ground, such as a natural bridge or a
cave. Level 0 is the ground today, and everything above it is a thin floor. A bridge of rock is neither.
