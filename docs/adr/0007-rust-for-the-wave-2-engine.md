# ADR0007 · Write the sim engine in Rust

**Accepted · 2026-12-22**

> The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in [BCP 14](https://www.rfc-editor.org/bcp/bcp14) [[RFC2119](https://www.rfc-editor.org/info/rfc2119/)] [[RFC8174](https://www.rfc-editor.org/info/rfc8174/)] when, and only when, they appear in all capitals, as shown here.

## Question

The first sim engine is in Python, and the browser game runs on it. Later, Xpired will have 3D graphics with
Unreal Engine 5. Unreal is a large program for making games, and it is written in C++. Python is too slow for much larger
maps, and hard to put into such a game: every player would have to get a whole Python with it. In which language should the
sim engine be that goes into the finished game?

(The name of this file says "wave 2", because we once planned the work in waves. This was the second one.)

> **Note, December 26, 2026:** The browser game is deleted. The game is in Unreal Engine 5 and runs on the sim engine in Rust, so nothing needs types for
> TypeScript any more.

## Decision

**Rust.** One library in [`engine`](../../engine) holds all the rules. A game does not talk to it directly, but to the
`SimMediator`, which is in a package of its own next to it. [How Xpired is built](../architecture.md) shows both.

## Why

Every language that is turned into machine code before it runs would have been fast enough. What decided is something else:
**the same orders have to lead to the same battle for years, on every computer, and mistakes have to show up early.**

- **The compiler finds mistakes that other languages let through.** In C++, a program can use a piece of memory that it has
  already given back, and then reads whatever is there now. Or it goes through a list while another part changes it. Rust
  does not compile such code.
- **Results do not depend on the computer.** Say that a `u8` holds 255 and somebody adds 1. That does not fit, which is
  called an overflow. We told Rust to stop the sim engine then, also in the finished game, and not to go on with a wrong
  number. [speed.md](../speed.md#compiler-options) says what that costs.
- **Tests, formatting, linting and libraries come with one tool,** which fits [ADR0001](0001-strict-sane-linting.md).
- **It fits into anything.** Some languages need a second program that always runs along, called a runtime. In Go and C#,
  it looks for memory that nobody uses any more, and may stop everything for a moment to do that. Rust has none, so our
  library can go into Unreal, a server or a browser.

The price is a second language next to C++, a thin layer between the two that somebody has to write and maintain, and a
compiler that is stricter than the others.

| Option | Why not |
| --- | --- |
| C++ | Unreal could call it without a layer. But a mistake with memory or an overflow may go unnoticed, and then do one thing on this computer and another thing on the next. The rules would also share their memory with the rest of the game, so a mistake in them could damage anything there. |
| Zig | It is simple and works well with C. It has no version 1.0 yet, so the language still changes under a project that is meant to last, and it has fewer libraries. |
| Go | Its runtime cleans up memory whenever it wants to, and would have to run inside Unreal, which does not expect that. Calling it from C++ is possible but clumsy. |
| C# | It is comfortable and fast enough, but it also brings a runtime that cleans up memory. It would fit Unity or Godot better than Unreal. |
| Stay with Python | It is good enough for today's maps, but [much slower](../speed.md) with larger maps and more units. It also cannot easily be part of a finished game. |

These reasons come from what is known about the languages. We tried only Rust, with movement and sight first. Those have the
most complicated rules, so they were the riskiest part. It gave the same answers as Python on thousands of maps.

## What follows for our code

**It only calculates.**

- The library MUST NOT open files, read a clock, use a network or draw anything. The `SimMediator` does that.
- Only the setup, which has the seed in it, and the orders decide how a battle goes. Everything else that could have an influence MUST be
  forbidden in [`clippy.toml`](../../engine/clippy.toml), such as the time of day. Clippy, the linter of Rust, then
  refuses code that uses it.
- Rules MUST use whole numbers only. Fractions such as `0.1` are rounded in a computer. Two processors or compilers may
  round differently, or add in another order, and then a shot hits here and misses there.
- An answer MUST NOT depend on the order of a hash map. In Rust, that order is another one in every run of the program.
  A `BTreeMap` always has the same.
- Where two choices are equally good, the documentation of the function MUST say which one wins. A bot that finds two
  equally good tiles takes the first by position, for example, and so does the bot in Python.

**A mistake must not do more harm than it has to.**

- A map or battle that breaks a limit MUST be an error, which means a `Result` that the caller can handle, and not a panic.
- A panic of the sim engine MUST NOT end the game. A panic means that our own code has a mistake. Usually it ends the
  program, but not at once: it leaves one function after the other, back to `main`. On that way, `catch_unwind` can stop it, and the
  `SimMediator` does that. She throws the battle away, because it may be half changed, and the player can load the last save.
  To write into the log where in the code it was, she adds a panic hook, which is a function that Rust calls at the start of every
  panic. A program has only one, so hers MUST call the one that was there before.
- With the setting `panic = "abort"`, a panic does end the program at once, and nobody can catch it. So no build may use that.
- The sim engine MUST NOT use `unsafe`. That is a word in Rust with which somebody tells the compiler "I have checked this
  myself, let me". Calls between Rust and C++ need it, because the compiler cannot see the other side. So the thin layer
  for Unreal MUST be a package of its own, and only that one may have it. That is the [Adapter](../architecture.md#how-a-program-in-c-calls-her).
- A panic MUST NOT get as far as C++, because Rust ends the program then. So the Adapter has a `catch_unwind` of its own around everything. It
  catches what the `SimMediator` does not, such as a mistake in her own code.

**Nobody changes or sees what they should not.**

- The state of a battle MUST change only in functions of the sim engine itself. Its fields are private.
- What a team knows SHOULD be a type of its own, and a bot SHOULD get nothing else. Then a bot that peeks
  does not compile. This is `TeamView`.
- The sim engine SHOULD work an answer out again instead of remembering it. An answer that is remembered can be out of
  date: a unit still "sees" somebody through a wall that has closed since. Where a measurement shows that it has to
  remember one, a test MUST compare every remembered answer with a fresh one.

**Threads,** which let a program do several things at the same time. Nothing uses them so far.

- One battle MUST run on one thread, because every order and every roll of the dice depends on those
  before it. Separate battles MAY run at the same time, and threads MAY share work that only reads a battle.
- Shared work MUST always give exactly the same result, however many threads there are and whichever of them is first.
  A test MUST compare it with the result of a single thread.

**Libraries.** Before writing a part, look for a crate, which is what Rust calls a library. Add it to the tables below
with the reason for taking it or not.

## When to reopen

Look at this again if the 3D graphics use something other than Unreal, or if one of these shows up when the sim
engine runs inside Unreal for the first time:

- A battle comes out differently than it does outside.
- Loading a battle takes half a second or more. That is our limit for every load, because nobody likes loading screens.
- A panic of the sim engine ends the game.

## Crates

You need this only when you want to add a library, or wonder why we do something ourselves. **Look at the license first:**
Xpired is under the MIT License, and people may put it into a game that they sell. The libraries have to allow that too. MIT and
Apache-2.0 do, and "or" means that we can choose. Ask before you take one with any other license.
The versions are those of December 2026.

**We use these.** The sim engine takes serde and serde_json, which makes 11 crates with everything those need
themselves. With the `SimMediator` it is 22, and the Adapter needs no more. Fewer are better, because each one can have mistakes too.

| For | Crate | License | Take it? |
| --- | --- | --- | --- |
| Reading and writing JSON | [serde](https://crates.io/crates/serde) 1.0.230 and [serde_json](https://crates.io/crates/serde_json) 1.0.157 | MIT or Apache-2.0 | **Yes.** They read the format of Python as it is, and refuse unknown fields. |
| Tests with random input, which can be repeated | [proptest](https://crates.io/crates/proptest) 1.12.0 | MIT or Apache-2.0 | **Yes**, for tests only. It makes up thousands of maps. When a test fails on one, it looks for a simpler map that fails too, so that somebody can see what is wrong. |
| SHA2-256 | [sha2](https://crates.io/crates/sha2) 0.11.3 | MIT or Apache-2.0 | **Yes**, for the `SimMediator` only. It makes the [checksums](../architecture.md#what-a-save-holds) of a save. The standard library of Rust has a hash for its hash maps only, which is another one in every run. |
| The ID of a battle | [uuid](https://crates.io/crates/uuid) 1.30.0 | Apache-2.0 or MIT | **Yes**, for the `SimMediator` only. It takes random numbers from the system, which the sim engine must not do. |
| Finding the compiler for C++ | [cc](https://crates.io/crates/cc) 1.16.0 | MIT or Apache-2.0 | **Yes**, for the tests of the Adapter only. They build a small program in C++. On Windows, the compiler is in no fixed place, and this crate knows how to find it. |
| The random seed of a battle | [getrandom](https://crates.io/crates/getrandom) 0.4.4 | MIT or Apache-2.0 | **Yes**, for the `SimMediator` only. It asks the system for a random number. uuid uses it for the same reason, so nothing new comes along. |
| Finding out where the time goes | [pprof](https://crates.io/crates/pprof) 0.15.0 | Apache-2.0 | **Yes**, for the program in [`engine/examples/profile`](../../engine/examples/profile) only, and only on Linux. It [makes a profile](../speed.md#where-the-time-goes) on cloud computers that do not allow `perf`. It does not compile on Windows. We take none of its extra features, such as pictures. It still brings 33 crates on Linux, itself included, and a game gets none of them. |

**We looked at these, and do not use them now.**

| For | Crate | License | Take it? |
| --- | --- | --- | --- |
| JSON | [simd-json](https://crates.io/crates/simd-json), [sonic-rs](https://crates.io/crates/sonic-rs) | Apache-2.0, the first one also MIT | No. They are faster, but loading a map takes 0.4 ms already. |
| JSON | [miniserde](https://crates.io/crates/miniserde), [nanoserde](https://crates.io/crates/nanoserde) | MIT or Apache-2.0 | No. They are smaller, but do less to check what they read. |
| Tests with random input | [hegeltest](https://crates.io/crates/hegeltest) 0.54.8 | MIT | Not yet. It is built on Hypothesis, which the Python tests use, but it is a beta that still changes. |
| Tests with random input | [quickcheck](https://crates.io/crates/quickcheck), [arbtest](https://crates.io/crates/arbtest) | MIT, with a second choice | No. Proptest describes a random map in less code. |
| Dice | [chacha20](https://crates.io/crates/chacha20) 0.10.2 | MIT or Apache-2.0 | No. Both sim engines have ChaCha20 by hand, in about 40 lines. [ADR0008](0008-secret-seeds-and-chacha20.md) says why. |
| Finding paths | [pathfinding](https://crates.io/crates/pathfinding) 4.17.0 | Apache-2.0 or MIT | No. The costs would be right, but it compares only costs, so which of two equal paths wins is left open. Putting that right takes about as much code as the search itself. |
| Finding paths | [petgraph](https://crates.io/crates/petgraph) 0.8.3 | MIT or Apache-2.0 | No. It wants the map as a graph, which is a list of points and the connections between them. Its search returns only what each way costs, and not the way. |
| Who sees which tiles | [bracket-pathfinding](https://crates.io/crates/bracket-pathfinding), [symmetric-shadowcasting](https://crates.io/crates/symmetric-shadowcasting), [doryen-fov](https://crates.io/crates/doryen-fov), [shadowcast](https://crates.io/crates/shadowcast) | CC0-1.0 for the second one, MIT for the others | No. They work on flat maps where a tile is either open or solid. None knows heights, walls between tiles, floors or people who lean around a corner. The first three had their last release between 2019 and 2022. |
| Following a line | [line_drawing](https://crates.io/crates/line_drawing) 1.0.1 | MIT | No. It lists the tiles on a line, but not how far along the line each of them is. We need that to know how high the line is there. |
| Collisions in three dimensions | [parry3d](https://crates.io/crates/parry3d) | Apache-2.0 | No. It calculates with fractions that are rounded, and then two computers can come to different answers. |
| Tables of tiles | [grid](https://crates.io/crates/grid), [ndarray](https://crates.io/crates/ndarray) | MIT, the second one also Apache-2.0 | No. They hold full rectangles, and our maps have gaps and several levels. |
| Measuring speed | [criterion](https://crates.io/crates/criterion), [divan](https://crates.io/crates/divan) | MIT or Apache-2.0 | Not yet. `compare_speed.py` and two small programs in `engine/examples` are enough so far. |
| TypeScript types | [ts-rs](https://crates.io/crates/ts-rs) 12.0.1 | MIT | Later, when the browser game uses Rust. Python makes the types until then. [specta](https://crates.io/crates/specta) and [typeshare](https://crates.io/crates/typeshare) are the alternatives. |
| Calling Rust from Python | [pyo3](https://crates.io/crates/pyo3) 0.30.1 | MIT or Apache-2.0 | Not yet. It supports Python 3.15. For the comparison, one line of JSON for each question is simpler, and most of the time goes to Python anyway. |
| Calling Rust from C++ | [cbindgen](https://crates.io/crates/cbindgen) 0.29.4, [cxx](https://crates.io/crates/cxx) 1.0.206 | MPL-2.0; MIT or Apache-2.0 | No. cbindgen writes the header from the code in Rust. Ours has four functions and is mostly explanation, so we write it by hand, and a test tries every example in it. cxx lets both languages use the types of the other, and then they have to be built together. JSON needs neither. |
