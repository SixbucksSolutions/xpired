# ADR0007 · Write the wave 2 engine in Rust

**Accepted · 2026-12-22**

> The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in [BCP 14](https://www.rfc-editor.org/bcp/bcp14) [[RFC2119](https://www.rfc-editor.org/info/rfc2119/)] [[RFC8174](https://www.rfc-editor.org/info/rfc8174/)] when, and only when, they appear in all capitals, as shown here.

## Question

Which language should the engine of wave 2 be written in, and which parts of it exist already?

## Decision

Rust. One library in [`engine`](../../engine) holds all the rules. Unreal calls it through a thin
C++ layer, and a small server gives the browser viewer the same messages.

- The library MUST NOT open files, read a clock, use a network or draw anything. The `SimMediator` does
  that, in a package of its own next to the library, and both Unreal and the server go through it.
- A panic of the sim engine MUST NOT end the game. The `SimMediator` catches it and throws the battle
  away, because it may be half changed. So no build may use `panic = "abort"`.
- The engine MUST NOT use `unsafe`. The layer for Unreal needs some, so it MUST be a package of its
  own.
- Rules MUST use whole numbers only, and a bad map or battle MUST be an error and not a crash.
- An answer MUST NOT depend on the order of a hash map. Where two choices are equally good, the
  documentation of the function MUST say which one wins.
- One battle MUST run on one thread, because every order and every roll of the dice depends on those
  before it. Separate battles MAY run at the same time, and threads MAY share work that only reads a
  battle.
- Work that is shared between threads MUST always give exactly the same output, however many threads
  there are and whichever of them is first. Wherever threads are used, a test MUST compare the
  output with that of a single thread.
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

They agree everywhere. The comparison covered these maps:

- The generated maps for the first 1,000 seeds. Each came a second time with hills and terraces, two
  more floors or both, and with other numbers in its rules. All of them were asked about as they
  were made, after doors were used, after obstacles were destroyed and after a building fell.
- 1,500 small random maps, and the strip described below.

Both engines said the same about every tile that people can stand on: each step, everywhere they can
go and at what cost, and everything they see. They also gave the same clear lines for 20.7 million
pairs of tiles. On the strip, this was asked about every 60th tile. Stairs were a step 6,774 times,
7,402 walls stood beside a hole in a floor, counted again after every change, and 1,758 buildings
left rubble.

The first mistake it found was one in the Python engine. In [one small
map](../../engine/tests/saved/line-between-two-slopes.json), a line goes exactly through the corner
where two slopes meet, under the first one and above the second. The Python engine let people see
along it, although the ground is solid. `tests/slow_sight.py` and the Rust engine did not. 12 of the
first 1,000 generated maps had such a line. It is fixed, and the tests have that map now.

That comparison came before the rest of the rules, so it does not cover the arcs in which grenades
fly, which glass a shot shatters, or how much cover somebody has. Whole battles do.
[`compare_fights.py`](../../tests/compare_fights.py) plays them in both engines: generated maps,
small random ones, and battles written by hand for what is rare. After each order it compares the
events, what each side learned and what can be done next, and it also gives orders that are not
allowed. In the last long run, the engines agreed on 366 battles on generated maps and 7,502 small
ones.

The bots came last, and the same program asks them for orders in every kind of battle, whoever plays
it. No difference came up there either.

The comparison was tested too. It found all of 236 mistakes made on purpose in a copy of the Python
engine, although some of those may only have stopped it instead of changing a rule. Of 42 in the
Rust engine it found 41, and the last one cannot change a battle.

Each engine also made and played 6,000 battles between bots on its own, starting from nothing
but the seed. More than two million events, and what each side knew of them, were the same to the byte.

These are the fastest of five runs in Rust and the first run in Python, in milliseconds. The
computer was a laptop with an Intel Core i7-13700H, 64 GB of memory and Windows 11, and little else
was running. All other times in this document are from the same one, while it was busier.

| | One map: Rust | Python | Ten maps in a strip: Rust | Python |
| --- | --- | --- | --- | --- |
| Tiles | 695 | 695 | 6,150 | 6,150 |
| Load the map | 0.4 | 14 | 4 | 194 |
| Destroy an obstacle | 0.005 | not measured | 0.06 | not measured |
| Where people can go, from every tile | 44 | 221 | 4,083 | 25,787 |
| What people see, from every tile | 31 | 158 | 304 | 1,708 |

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
right. The battle in Rust does this. These numbers do not include the rest of the rules.

With all rules, reading the setup and every order of a battle over 20 turns, playing it and writing
all events takes 49 to 67 milliseconds in Rust. The Python engine needs 116 to 376 to replay the
same battles. They are the six of `test_loading_and_starting_stay_under_the_limit`. On a map with
hills everywhere and two more floors on every roof, it is 108 against 332. All of these were measured
on a cloud computer with 8 Arm Neoverse-V3 processors and nothing else to do. The engine has become
faster since then, as [speed.md](../speed.md) shows.

Bots remember nothing in Rust, because they do not have to. On the same computer while it was busy, two of them play
an average battle of 51 orders in 21 milliseconds, against 135 in Python. The six long battles take
75 to 94, against 488 to 1,992. The slowest single order took 0.8 milliseconds, against 170.

Threads would not help here. Apart from the 16 milliseconds, eight of them could at best bring the
first column down to 38, 74 and 79 milliseconds, and not asking again is faster than that. One look
around takes only 0.05 to 0.1 milliseconds, which is too little to hand to another thread.

## Crates

All licenses here allow use in an MIT project, unless the table says otherwise. The versions are
those of December 2026.

| For | Crate | License | Take it? |
| --- | --- | --- | --- |
| Reading and writing JSON | [serde](https://crates.io/crates/serde) 1.0.230 and [serde_json](https://crates.io/crates/serde_json) 1.0.157 | MIT or Apache-2.0 | **Yes.** They read the format of the Python engine as it is, and refuse unknown fields. |
| JSON | [simd-json](https://crates.io/crates/simd-json), [sonic-rs](https://crates.io/crates/sonic-rs) | Apache-2.0, the first one also MIT | No. They are faster, but loading a map takes 0.4 ms already. |
| JSON | [miniserde](https://crates.io/crates/miniserde), [nanoserde](https://crates.io/crates/nanoserde) | MIT or Apache-2.0 | No. They are smaller, but do less to check what they read. |
| Tests with random input | [proptest](https://crates.io/crates/proptest) 1.12.0 | MIT or Apache-2.0 | **Yes**, for tests only. It makes a failing map as simple as it can. |
| Tests with random input | [hegeltest](https://crates.io/crates/hegeltest) 0.54.8 | MIT | Not yet. It is built on Hypothesis, which the Python tests use, but it is a beta that still changes. |
| Tests with random input | [quickcheck](https://crates.io/crates/quickcheck), [arbtest](https://crates.io/crates/arbtest) | MIT, with a second choice | No. Proptest describes a random map in less code. |
| Dice | [rand_xoshiro](https://crates.io/crates/rand_xoshiro) 0.8.2 | MIT or Apache-2.0 | No. It has the same generator, SplitMix64, and would give the same rolls. But the generator is five lines that never change, and the crate brings a second one along. Turning a number into a roll would still be ours. |
| Random numbers | [chacha20](https://crates.io/crates/chacha20) 0.10.2 | MIT or Apache-2.0 | **Yes.** It is ChaCha20 as in RFC 8439. The Python engine has one written by hand, so that each checks the other. It brings 8 more crates along, 7 on Arm. |
| SHA2-256 | [sha2](https://crates.io/crates/sha2) 0.11.3 | MIT or Apache-2.0 | **Yes**, for the `SimMediator` only. The standard library has no hash that is the same in every language, and nobody should write their own. |
| The ID of a battle | [uuid](https://crates.io/crates/uuid) 1.30.0 | Apache-2.0 or MIT | **Yes**, for the `SimMediator` only. It takes random numbers from the system, which the sim engine must not do. |
| The random seed of a battle | [getrandom](https://crates.io/crates/getrandom) 0.4.4 | MIT or Apache-2.0 | **Yes**, for the `SimMediator` only. It asks the system for a random number. uuid uses it for the same reason, so nothing new comes along. |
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

The engine and its programs use 3 crates directly and 20 with everything those need, or 19 on
Arm. 5 of them only run while it is being compiled.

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
| Stay with Python | It is good enough for today's maps. On the strip, one search for where a unit can go takes about 5 milliseconds, and a bot asks for many. It also cannot easily be part of a finished game. |

These reasons come from what is known about the languages. Only Rust was tested.

## How the rest was compared

After this test came the rest of the rules, compared as whole battles with the same orders in both
engines, as [ADR0003](0003-python-engine-as-witness.md) asks. These rules still hold for whatever is
added later:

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
