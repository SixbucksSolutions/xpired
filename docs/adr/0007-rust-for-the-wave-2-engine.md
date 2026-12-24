# ADR0007 · Write the sim engine in Rust

**Accepted · 2026-12-22**

> The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in [BCP 14](https://www.rfc-editor.org/bcp/bcp14) [[RFC2119](https://www.rfc-editor.org/info/rfc2119/)] [[RFC8174](https://www.rfc-editor.org/info/rfc8174/)] when, and only when, they appear in all capitals, as shown here.

## Question

The first sim engine is in Python. It is good for trying out rules, but it cannot easily be part of a finished
game. Which language should the one that lasts be written in?

## Decision

Rust. One library in [`engine`](../../engine) holds all the rules. The `SimMediator`, in a package of its own next
to it, is the only way to it from a game. [How Xpired is built](../architecture.md) shows both.

- The library MUST NOT open files, read a clock, use a network or draw anything. The `SimMediator` does that.
- Only the setup, the orders and the seed decide how a battle goes. Whatever else could MUST be in
  [`clippy.toml`](../../engine/clippy.toml), which lists what the library cannot use.
- A panic of the sim engine MUST NOT end the game. The `SimMediator` catches it and throws the battle
  away, because it may be half changed. So no build may use `panic = "abort"`.
- The sim engine MUST NOT use `unsafe`. Unreal will need a thin layer in C++ that calls Rust, and that needs
  some, so it MUST be a package of its own.
- Rules MUST use whole numbers only. A map or battle that breaks a limit MUST be an error and not a crash.
- An answer MUST NOT depend on the order of a hash map. Where two choices have the same score, the
  documentation of the function MUST say which one wins.
- One battle MUST run on one thread, because every order and every roll of the dice depends on those
  before it. Separate battles MAY run at the same time, and threads MAY share work that only reads a
  battle.
- Work that is shared between threads MUST always give exactly the same output, however many threads
  there are and whichever of them is first. Wherever threads are used, a test MUST compare the
  output with that of a single thread. Nothing uses them so far.
- Only the sim engine's own functions MUST be able to change the state of a battle.
- What a team knows SHOULD be a type of its own, and a bot SHOULD get nothing else. Then a bot that peeks
  does not compile.
- The sim engine SHOULD work an answer out again instead of remembering it. Where a measurement shows
  that it has to remember one, a test MUST compare every remembered answer with a fresh one.
- Before writing a part, look for a crate, and add it to the table below with the reason for taking
  it or not.

## Why

Speed was not in doubt with any of the compiled languages. What decides is that the same orders have
to lead to the same battle for years, on every computer, and that mistakes show up early.

- The compiler refuses code that uses memory that is gone, or that changes a map while something
  else reads it.
- Results do not depend on the computer. A sum that does not fit stops the sim engine, also in a release
  build. [speed.md](../speed.md#compiler-options) says what that costs.
- Tests, formatting, linting and libraries come with one tool, which fits
  [ADR0001](0001-strict-sane-linting.md).
- The library has no runtime of its own, so it can go into Unreal, a server or a browser.

The price is a second language next to C++ for Unreal, a thin layer between the two that somebody
has to write and maintain, and a compiler that is stricter than the others.

| Option | Why not |
| --- | --- |
| C++ | Unreal could call it without a layer. But a mistake with memory or a sum that does not fit may go unnoticed and give a different battle on another computer. A mistake in the rules would also be able to damage everything else in the game. |
| Zig | It is simple and works well with C. It has no version 1.0 yet, so the language still changes under a project that is meant to last, and it has fewer libraries. |
| Go | It has a runtime that cleans up memory on its own schedule, and that would have to run inside Unreal. Calling it from C++ is possible but clumsy. |
| C# | It is comfortable and fast enough, but it also brings a runtime that cleans up memory. It would fit Unity or Godot better than Unreal. |
| Stay with Python | It is good enough for today's maps, but [much slower](../speed.md) with larger maps and more units. It also cannot easily be part of a finished game. |

These reasons come from what is known about the languages. Only Rust was tested, with movement and sight first,
because they were the riskiest part. It gave the same answers as Python on thousands of maps.

## Crates

All licenses here allow use in an MIT project, unless the table says otherwise. The versions are
those of December 2026.

| For | Crate | License | Take it? |
| --- | --- | --- | --- |
| Reading and writing JSON | [serde](https://crates.io/crates/serde) 1.0.230 and [serde_json](https://crates.io/crates/serde_json) 1.0.157 | MIT or Apache-2.0 | **Yes.** They read the format of Python as it is, and refuse unknown fields. |
| JSON | [simd-json](https://crates.io/crates/simd-json), [sonic-rs](https://crates.io/crates/sonic-rs) | Apache-2.0, the first one also MIT | No. They are faster, but loading a map takes 0.4 ms already. |
| JSON | [miniserde](https://crates.io/crates/miniserde), [nanoserde](https://crates.io/crates/nanoserde) | MIT or Apache-2.0 | No. They are smaller, but do less to check what they read. |
| Tests with random input | [proptest](https://crates.io/crates/proptest) 1.12.0 | MIT or Apache-2.0 | **Yes**, for tests only. It makes a failing map as simple as it can. |
| Tests with random input | [hegeltest](https://crates.io/crates/hegeltest) 0.54.8 | MIT | Not yet. It is built on Hypothesis, which the Python tests use, but it is a beta that still changes. |
| Tests with random input | [quickcheck](https://crates.io/crates/quickcheck), [arbtest](https://crates.io/crates/arbtest) | MIT, with a second choice | No. Proptest describes a random map in less code. |
| Dice | [chacha20](https://crates.io/crates/chacha20) 0.10.2 | MIT or Apache-2.0 | No. Both sim engines have ChaCha20 by hand, in about 40 lines. [ADR0008](0008-secret-seeds-and-chacha20.md) says why. |
| SHA2-256 | [sha2](https://crates.io/crates/sha2) 0.11.3 | MIT or Apache-2.0 | **Yes**, for the `SimMediator` only. The standard library has no hash that is the same in every language, and nobody should write their own. |
| The ID of a battle | [uuid](https://crates.io/crates/uuid) 1.30.0 | Apache-2.0 or MIT | **Yes**, for the `SimMediator` only. It takes random numbers from the system, which the sim engine must not do. |
| The random seed of a battle | [getrandom](https://crates.io/crates/getrandom) 0.4.4 | MIT or Apache-2.0 | **Yes**, for the `SimMediator` only. It asks the system for a random number. uuid uses it for the same reason, so nothing new comes along. |
| Finding paths | [pathfinding](https://crates.io/crates/pathfinding) 4.17.0 | Apache-2.0 or MIT | No. The costs would be right, but it compares only costs, so which of two equal paths wins is left open. Putting that right takes about as much code as the search itself. |
| Finding paths | [petgraph](https://crates.io/crates/petgraph) 0.8.3 | MIT or Apache-2.0 | No. It wants the map as a graph, and its search returns only the costs and not the way. |
| Fields of view | [bracket-pathfinding](https://crates.io/crates/bracket-pathfinding), [symmetric-shadowcasting](https://crates.io/crates/symmetric-shadowcasting), [doryen-fov](https://crates.io/crates/doryen-fov), [shadowcast](https://crates.io/crates/shadowcast) | CC0-1.0 for the second one, MIT for the others | No. They work on flat maps where a tile is either open or solid. None knows heights, walls between tiles, floors or leaning. The first three had their last release between 2019 and 2022. |
| Following a line | [line_drawing](https://crates.io/crates/line_drawing) 1.0.1 | MIT | No. It lists the tiles on a line, but not when the line gets there, and that decides how high it is. |
| Collisions in three dimensions | [parry3d](https://crates.io/crates/parry3d) | Apache-2.0 | No. It uses fractions that are rounded. |
| Tables of tiles | [grid](https://crates.io/crates/grid), [ndarray](https://crates.io/crates/ndarray) | MIT, the second one also Apache-2.0 | No. They hold full rectangles, and our maps have gaps and several levels. |
| Measuring speed | [criterion](https://crates.io/crates/criterion), [divan](https://crates.io/crates/divan) | MIT or Apache-2.0 | Not yet. `compare_speed.py` and a small program are enough so far. |
| TypeScript types | [ts-rs](https://crates.io/crates/ts-rs) 12.0.1 | MIT | Later, when the browser game uses Rust. Python makes the types until then. [specta](https://crates.io/crates/specta) and [typeshare](https://crates.io/crates/typeshare) are the alternatives. |
| Calling Rust from Python | [pyo3](https://crates.io/crates/pyo3) 0.30.1 | MIT or Apache-2.0 | Not yet. It supports Python 3.15. For the comparison, one line of JSON for each question is simpler, and most of the time goes to Python anyway. |
| Calling Rust from C++ | [cbindgen](https://crates.io/crates/cbindgen) 0.29.4, [cxx](https://crates.io/crates/cxx) 1.0.206 | MPL-2.0; MIT or Apache-2.0 | Decide in the graphics test. cbindgen writes a header while building and does not become part of the game, so its license is fine. |

The sim engine uses 2 crates directly, and 11 with everything those need. With the `SimMediator` it is 22.

## When to reopen

Look at this again if the 3D graphics use something other than Unreal, or if the graphics test (#21 on the board)
shows one of these inside Unreal:

- A battle comes out differently than it does outside.
- Loading a battle takes half a second or more.
- A panic of the sim engine ends the game.
