# ADR0007 · Write the wave 2 engine in Rust

**Proposed · 2026-12-22**

> The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in [BCP 14](https://www.rfc-editor.org/bcp/bcp14) [[RFC2119](https://www.rfc-editor.org/info/rfc2119/)] [[RFC8174](https://www.rfc-editor.org/info/rfc8174/)] when, and only when, they appear in all capitals, as shown here.

## Question

Which language should the engine of wave 2 be written in, and which parts of it exist already?

## Decision

Rust. One library in [`engine`](../../engine) holds all the rules. Unreal calls it through a thin
C++ layer, and a small server gives the browser viewer the same messages.

- The library MUST NOT open files, read a clock, use a network or draw anything. Programs around it
  do that.
- The engine MUST NOT use `unsafe`. The layer for Unreal needs some, so it MUST be a package of its
  own.
- Rules MUST use whole numbers only, and a bad map or battle MUST be an error and not a crash.
- An answer MUST NOT depend on the order of a hash map. Where two choices are equally good, the
  documentation of the function MUST say which one wins.
- Only the engine's own functions MUST be able to change the state of a battle.
- The engine SHOULD work an answer out again instead of remembering it. Where a measurement shows
  that it has to remember one, a test MUST compare every remembered answer with a fresh one.
- Before writing a part, look for a crate, and add it to the table below with the reason for taking
  it or not.

## What was tested

The dice, movement and sight were the riskiest part, so they were written first. The new code
follows each line of sight from tile to tile, as the rules in
[ADR0005](0005-sight-with-real-heights.md) describe it, and does not copy the slices of the Python
engine. [`compare_engines.py`](../../tests/compare_engines.py) asks both engines the same questions.

@@RESULT@@

The first mistake it found is one in the Python engine. In [one small
map](../../engine/tests/saved/line-between-two-slopes.json), a line goes into a slope, under its
high corner, and comes out exactly where the next slope begins. The Python engine lets people see
along it. `tests/slow_sight.py` and the Rust engine do not, and the ground is solid. It happened on
some maps with hills, and not on the maps that are generated today.

These are the fastest of five runs in Rust and the first run in Python, in milliseconds, while the
computer was also busy with other work.

| | One map: Rust | Python | Ten maps in a strip: Rust | Python |
| --- | --- | --- | --- | --- |
| Tiles | 605 | 605 | 6,020 | 6,020 |
| Load the map | 0.3 | 11 | 5 | 175 |
| Destroy an obstacle | 0.01 | not measured | 0.08 | not measured |
| Where people can go, from every tile | 43 | 274 | 4,850 | 39,950 |
| What people see, from every tile | 26 | 176 | 408 | 2,440 |

The strip follows a river that bends, and about half of the rectangle around it is empty. One look
around takes as long there as on a small map, about 0.05 to 0.1 milliseconds. Going everywhere takes
longer because there is more to walk to.

Each tile takes about 110 bytes with its edges, and each place in the rectangle around the map 24,
even where there is no tile. That is about 1 MB for the strip. With 75 maps in a row, which is
43,098 tiles, the map still loads in 48 milliseconds, so there is no reason to make tiles smaller.

### What this means for loading a battle

The Python engine asks what everybody sees after each event, and remembers the answers. The Rust
engine got the same questions as the three longest test battles, and remembered nothing.

| Battle | Every question | Only what changed |
| --- | --- | --- |
| Flat map | 194 ms | 25 ms |
| Hills and floors | 480 ms | 49 ms |
| The same, and a building falls | 523 ms | 65 ms |

About 16 milliseconds of each are for starting the program and loading the map. The first column
breaks the limit of half a second, or leaves too little room for everything else. In the second one,
nobody looks again before they move or something on the map changes. That is enough, and it is
simple: any change to the map throws all views away, so nothing has to work out which ones are still
right. The battle in Rust has to do this. These numbers do not include the rest of the rules, which
are not written yet.

## Crates

All licenses here allow use in an MIT project, unless the table says otherwise. The versions are
those of December 2026.

| For | Crate | License | Take it? |
| --- | --- | --- | --- |
| Reading and writing JSON | [serde](https://crates.io/crates/serde) 1.0.230 and [serde_json](https://crates.io/crates/serde_json) 1.0.157 | MIT or Apache-2.0 | **Yes.** They read the format of the Python engine as it is, and refuse unknown fields. |
| JSON | [simd-json](https://crates.io/crates/simd-json), [sonic-rs](https://crates.io/crates/sonic-rs) | Apache-2.0, the first one also MIT | No. They are faster, but loading a map takes 0.3 ms already. |
| JSON | [miniserde](https://crates.io/crates/miniserde), [nanoserde](https://crates.io/crates/nanoserde) | MIT or Apache-2.0 | No. They are smaller, but do less to check what they read. |
| Tests with random input | [proptest](https://crates.io/crates/proptest) 1.12.0 | MIT or Apache-2.0 | **Yes**, for tests only. It makes a failing map as simple as it can. |
| Tests with random input | [hegeltest](https://crates.io/crates/hegeltest) 0.54.8 | MIT | Not yet. It is built on Hypothesis, which the Python tests use, but it is a beta that still changes. |
| Tests with random input | [quickcheck](https://crates.io/crates/quickcheck), [arbtest](https://crates.io/crates/arbtest) | MIT, with a second choice | No. Proptest describes a random map in less code. |
| Dice | [rand_xoshiro](https://crates.io/crates/rand_xoshiro) 0.8.2 | MIT or Apache-2.0 | No. It has the same generator, SplitMix64, and would give the same rolls. But the generator is five lines that never change, and the crate brings a second one along. Turning a number into a roll would still be ours. |
| Finding paths | [pathfinding](https://crates.io/crates/pathfinding) 4.17.0 | Apache-2.0 or MIT | No. The costs would be right, but it compares only costs, so which of two equal paths wins is left open. Putting that right takes about as much code as the search itself. |
| Finding paths | [petgraph](https://crates.io/crates/petgraph) 0.8.3 | MIT or Apache-2.0 | No. It wants the map as a graph, and its search returns only the costs and not the way. |
| Fields of view | [bracket-pathfinding](https://crates.io/crates/bracket-pathfinding), [symmetric-shadowcasting](https://crates.io/crates/symmetric-shadowcasting), [doryen-fov](https://crates.io/crates/doryen-fov), [shadowcast](https://crates.io/crates/shadowcast) | CC0-1.0 for the second one, MIT for the others | No. They work on flat maps where a tile is either open or solid. None knows heights, walls between tiles, floors or leaning. The first three had their last release between 2019 and 2022. |
| Following a line | [line_drawing](https://crates.io/crates/line_drawing) 1.0.1 | MIT | No. It lists the tiles on a line, but not when the line gets there, and that decides how high it is. |
| Collisions in three dimensions | [parry3d](https://crates.io/crates/parry3d) | Apache-2.0 | No. It uses fractions that are rounded. |
| Tables of tiles | [grid](https://crates.io/crates/grid), [ndarray](https://crates.io/crates/ndarray) | MIT, the second one also Apache-2.0 | No. They hold full rectangles, and our maps have gaps and several levels. |
| Measuring speed | [criterion](https://crates.io/crates/criterion), [divan](https://crates.io/crates/divan) | MIT or Apache-2.0 | Not yet. A small program that prints five times is enough so far. |
| TypeScript types | [ts-rs](https://crates.io/crates/ts-rs) 12.0.1 | MIT | Later, when the server is in Rust. The Python engine makes the types until then. [specta](https://crates.io/crates/specta) and [typeshare](https://crates.io/crates/typeshare) are the alternatives. |
| Calling Rust from Python | [pyo3](https://crates.io/crates/pyo3) 0.30.1 | MIT or Apache-2.0 | Not yet. It supports Python 3.15. For the comparison, one line of JSON for each question is simpler, and most of the time goes to the Python engine anyway. |
| Calling Rust from C++ | [cbindgen](https://crates.io/crates/cbindgen) 0.29.4, [cxx](https://crates.io/crates/cxx) 1.0.206 | MPL-2.0; MIT or Apache-2.0 | Decide in the graphics test. cbindgen writes a header while building and does not become part of the game, so its license is fine. |

The engine and its programs use 2 crates directly and 11 with everything those need. 5 of the 11
only run while it is being compiled.

## Why

Speed was not in doubt with any of the compiled languages. What decides is that the same orders have
to lead to the same battle for years, on every computer, and that mistakes show up early.

- The compiler refuses code that uses memory that is gone, or that changes a map while something
  else reads it.
- Results do not depend on the computer. A sum that does not fit stops the engine, also in a release
  build. In this test that cost at most a sixth of the time.
- Tests, formatting, linting and libraries come with one tool, which fits
  [ADR0001](0001-strict-sane-linting.md).
- The library has no runtime of its own, so it can go into Unreal, a server or a browser.

The price is a second language next to C++ for Unreal, a thin layer between the two that somebody
has to write and maintain, and a compiler that is stricter than the others.

| Option | Why not |
| --- | --- |
| C++ | Unreal could call it without a layer. But a mistake with memory or a sum that does not fit may go unnoticed and give a different battle on another computer. A mistake in the rules engine would also be able to damage everything else in the game. |
| Zig | It is simple and works well with C. It has no version 1.0 yet, so the language still changes under a project that is meant to last, and it has fewer libraries. |
| Go | It has a runtime that cleans up memory on its own schedule, and that would have to run inside Unreal. Calling it from C++ is possible but clumsy. |
| C# | It is comfortable and fast enough, but it also brings a runtime that cleans up memory. It would fit Unity or Godot better than Unreal. |
| Stay with Python | It is good enough for today's maps. On the strip, one search for where a unit can go takes about 8 milliseconds, and a bot asks for many. It also cannot easily be part of a finished game. |

These reasons come from what is known about the languages. Only Rust was tested.

## What comes after this test

The next step is the rest of the rules, compared as whole battles with the same orders in both
engines, as [ADR0003](0003-python-engine-as-witness.md) asks.

- Battles between bots are not enough. In 40 of them, no building collapsed and no unit used a door
  from beside it. The comparison MUST also use random legal orders, and maps made for rare things.
- It MUST count what came up, and fail when something that matters did not. The comparison of maps
  does that already. While it was being written, it showed that no door had ever been closed and
  that no low wall had stood on a ledge.
- A test SHOULD be able to say what the dice roll, and MUST then fail when some of those rolls are
  left over.
- What a side knows SHOULD be a type of its own, and a bot SHOULD get nothing else. Then a bot that
  peeks does not compile.
- When the engines disagree, the orders and both results SHOULD be saved as a small file that can
  become a test, as the comparison of maps does.

## When to reopen

Look at this again if the graphics test shows that Unreal and Rust do not work well together, if
wave 3 uses something other than Unreal, or if writing the first few rules takes much longer than
the same rules did in Python.
