# How fast the two engines are

**December 23, 2026**

The Rust engine plays a whole battle, from the seed to the winner, 15 times as fast as the Python
engine: 9.7 milliseconds against 147. That is the average of 600 battles. Both engines produced the
same events in every one.

The first measurement that day gave 8.8 times. A profile then showed work that nobody needed, and
the tables have the Rust engine before and after that was gone.

These numbers are a record of that day. To measure again, close other programs and run
`uv run python tests/compare_speed.py`. Unless it says otherwise, everything here ran on a cloud
computer with 4 Arm Neoverse-V3 processors.

## Ordinary battles

Seeds 0 to 599, four at a time. Averages in milliseconds.

| Work | Python | Rust before | Rust now | Times as fast as Python |
| --- | --- | --- | --- | --- |
| Whole battle, from the seed to the winner | 147 | 16.6 | 9.7 | 15 |
| Make the map | 22 | 1.1 | 1.1 | 21 |
| Start the battle | 11 | 0.69 | 0.55 | 20 |
| Two bots play it to the end | 113 | 14.9 | 8.1 | 14 |
| Replay the recorded orders, without bots | 42 | 13.2 | 6.6 | 6.5 |
| Read the recording | 3.9 | 0.70 | 0.70 | 5.6 |
| Write the recording | 3.9 | 0.12 | 0.12 | 33 |

## What a player waits for

The same 600 battles, in milliseconds.

| Wait | Python average | Python slowest | Rust average | Rust slowest |
| --- | --- | --- | --- | --- |
| Load a battle before its last order | 48 | 96 | 7.3 | 15 |
| An order, and the choices after it | 1.8 | 43 | 0.17 | 2.7 |

An order that ends the turn does not include the turn of the aliens, which is not measured by itself.

The first battle in a new Python process takes longer to start (26 instead of 13) and to load (77
instead of 60), because the engine remembers some answers between battles. In Rust, only the first
map takes longer (2.3 instead of 1.2).

## Larger battles

One battle at a time, with one thing made larger and nobody able to die. Each number is the average
of two. Replaying the recorded orders, in milliseconds:

| Battle | Python | Rust before | Rust now | Times as fast as Python |
| --- | --- | --- | --- | --- |
| 9 units, 10 turns, 695 tiles | 77 | 27 | 12 | 6.5 |
| 4,903 tiles | 243 | 43 | 21 | 11 |
| 36 units | 292 | 202 | 54 | 5.4 |
| 80 turns | 210 | 112 | 43 | 4.8 |

Before, 36 units left almost nothing of the lead: 1.4 times as fast.

## What the profile showed

In a replay, 97 to 99% of the time went into working out what both sides see after every step. Two
things there were worth changing:

- **Sorting tiles.** After every step, the engine put together all tiles that anybody sees, and
  sorted them. With 36 units, that was half of all the time. Each view is a set of bits now, in the
  order of the map, so there is nothing to sort.
- **Following lines of sight.** Every surface on the way was multiplied by the length of the line, to
  avoid fractions. Now the height of the line is divided once for each tile, and most tiles are
  known to be flat. The compiler is also told to put three functions in the place where they are
  used.

What each unit sees is still forgotten whenever the map changes, as
[ADR0007](adr/0007-rust-for-the-wave-2-engine.md) decided. Following lines of sight is now almost 90%
of a replay. Doing that less often is the next step, if it is ever needed.

## Compiler options

Compared with the usual release build, before and after the changes above. A battle played by two
bots:

| Option | Before | After | Used |
| --- | --- | --- | --- |
| `opt-level = 2` instead of 3 | 3% slower | 8% slower | No |
| `lto = "fat"` with `codegen-units = 1` | 1% faster | No difference | No, it only makes builds slower |
| `lto = "thin"`, `panic = "abort"`, or code for this processor only | At most 1% | Not measured | No |
| `overflow-checks = false` | 26% faster | About 13% faster in a replay | No, see below |
| A build guided by a profile | Not measured | 19% faster | Not yet |

- **Overflow checks stay on.** A sum that does not fit has to stop the engine, and not change a
  battle without a word.
- **A guided build** keeps those checks. It takes a second build and a set of battles to learn from,
  on every kind of computer. That is worth it for a finished game, and not while the engine changes.

The options do not change what a profile says about large parts: with each of four sets of options,
95 to 97% of a replay was working out what both sides see. They do change what it says about single
functions. The same one had 1% or 68%, because the compiler had put it into others. So a profile of
this engine is only good for large parts, and for counting how often something happens.

## On a laptop

This was measured before the changes, on a Windows 11 laptop with an Intel processor. It was plugged
in, with a browser and other ordinary programs open. Seeds 0 to 99, one at a time, as averages in
milliseconds. The last column is for the same 100 battles on the cloud computer, also before the
changes.

| Work | Python | Rust | Times as fast | The same in the cloud |
| --- | --- | --- | --- | --- |
| Whole battle, from the seed to the winner | 169 | 19 | 8.9 | 8.8 |
| Make the map | 24 | 1.4 | 18 | 22 |
| Two bots play it to the end | 131 | 17 | 7.8 | 7.6 |
| Replay the recorded orders, without bots | 50 | 15 | 3.4 | 3.2 |
| Load a battle before its last order | 58 | 16 | 3.7 | 3.5 |
| An order, and the choices after it | 2.1 | 0.34 | 6.2 | 5.9 |

A whole battle takes about 17% longer there in both engines. Larger battles change the picture in the
same way: replaying is 6.0 times as fast in Rust on the largest map, and 1.6 times with 36 units. The
slowest order took 62 milliseconds in Python and 2.3 in Rust.
