# How fast the two engines are

**December 23, 2026**

The Rust engine plays a whole battle, from the seed to the winner, 8.8 times as fast as the Python
engine: 17 milliseconds against 147. That is the average of 600 battles. Both engines produced the
same events in every one. On a laptop, Rust was 8.9 times as fast.

These numbers are a record of that day. To measure again, close other programs and run
`uv run python tests/compare_speed.py`.

## Ordinary battles

Seeds 0 to 599, four at a time, on a cloud computer with 4 Arm Neoverse-V3 processors. Averages in
milliseconds.

| Work | Python | Rust | Times as fast |
| --- | --- | --- | --- |
| Whole battle, from the seed to the winner | 147 | 17 | 8.8 |
| Make the map | 22 | 1.1 | 21 |
| Start the battle | 11 | 0.69 | 16 |
| Two bots play it to the end | 113 | 15 | 7.6 |
| Replay the recorded orders, without bots | 43 | 13 | 3.2 |
| Read the recording | 3.9 | 0.70 | 5.6 |
| Write the recording | 3.9 | 0.12 | 33 |

## What a player waits for

The same 600 battles, in milliseconds.

| Wait | Python average | Python slowest | Rust average | Rust slowest |
| --- | --- | --- | --- | --- |
| Load a battle before its last order | 48 | 95 | 14 | 26 |
| An order, and the choices after it | 1.8 | 41 | 0.31 | 5.1 |

An order that ends the turn does not include the turn of the aliens, which is not measured by itself.

The first battle in a new Python process takes longer to start (26 instead of 13) and to load (77
instead of 59), because the engine remembers some answers between battles. In Rust, only the first
map takes longer (2.3 instead of 1.3).

## Larger battles

On the same computer, one battle at a time, with one thing made larger and nobody able to die. Each
number is the average of two. Replaying the recorded
orders, in milliseconds:

| Battle | Python | Rust | Times as fast |
| --- | --- | --- | --- |
| 9 units, 10 turns, 695 tiles | 77 | 27 | 2.9 |
| 4,903 tiles | 242 | 43 | 5.6 |
| 36 units | 291 | 202 | 1.4 |
| 80 turns | 209 | 112 | 1.9 |

- **Large maps suit Rust.** Seven times as many tiles take only 1.6 times as long.
- **Many units do not.** Four times as many give 3.8 times as many orders, and take 7.6 times as
  long. In Python, that is 3.8 times as long. With bots, Rust still plays that battle 4.4 times as
  fast.
- **What is known about the reason:** with 36 units, Rust spends about a third of the replay on
  working out what units see. It does that about 1,100 times, and Python about 840 times, because
  Python throws away fewer views when the map changes. Where the other two thirds go is not known.
  That is for the profile (#65).

## Memory

For 600 battles in four processes, the most that one of them needed was 93 MiB in Python and 7 MiB in
Rust.

## On a laptop

A Windows 11 laptop with an Intel processor, plugged in, with a browser and other ordinary programs
open. Seeds 0 to 99, one at a time, as averages in milliseconds. The last column is for the same
100 battles on the cloud computer.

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
