# How fast the two engines are

**December 23, 2026**

> The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in [BCP 14](https://www.rfc-editor.org/bcp/bcp14) [[RFC2119](https://www.rfc-editor.org/info/rfc2119/)] [[RFC8174](https://www.rfc-editor.org/info/rfc8174/)] when, and only when, they appear in all capitals, as shown here.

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

The hardest battles to load that we know are the seven that the tests and the
[handoff](handoff.md) mention: 20 turns in which nobody can die, on hills, on ruins or with more
floors. They take 20 to 58 milliseconds in Rust, and 117 to 369 in Python.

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

In a battle played by bots, two thirds of the gain came from the first change, and with 36 units
almost nine tenths.

With U units on a side that see V tiles each, and T tiles on the map, putting the views together took
O(U·V log(U·V)) and takes O(U·T/64 + T) now. Following lines is as much work as before for one look,
O(N·L) for N tiles in range and lines of length L. Only each tile on the way costs less.

What each unit sees is still forgotten whenever the map changes, as
[ADR0007](adr/0007-rust-for-the-wave-2-engine.md) decided. Following lines of sight is now almost 90%
of a replay.

## Compiler options

`cargo build` does not optimize at all, and `cargo build --release` uses `opt-level = 3`. Speed MUST
be measured with `--release`, because without it the engine is about as slow as the one in Python.
The average of 30 whole battles, after the changes above:

| `opt-level` | Milliseconds |
| --- | --- |
| 0 | 149 |
| 1 | 11.4 |
| 2 | 10.7 |
| 3, which we use | 10.0 |
| s, for a small program | 14.1 |

Other options, compared with the usual release build, before and after the changes above. A battle
played by two bots:

| Option | Before | After | Used |
| --- | --- | --- | --- |
| `opt-level = 2` instead of 3 | 3% slower | 8% slower | No |
| `lto = "fat"` with `codegen-units = 1` | 1% faster | No difference | No, it only makes builds slower |
| `lto = "thin"` or `panic = "abort"` | At most 1% | Not measured | No |
| Code for this processor only | At most 1% | 0.3% faster, and nothing [on AMD](#amd-against-graviton5) | No |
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

### How to make a profile

A host may not allow `perf`. A small program outside this repository works everywhere on Linux: it
uses the engine as a library, replays a recording for a few seconds, and samples itself with the crate
[pprof](https://crates.io/crates/pprof). It needs `debug = 1` in its release profile, which changes
nothing about the code that runs. Count the samples in which a function is anywhere on the stack.

## When these lists go out of date

Every entry in the next two lists names what it rests on. Files are in `engine/src`, and the hot loop
in `sight.rs` is `is_clear` with everything it calls.

- Whoever rewrites a large part of that code MUST look at the entries that rest on it again.
- An entry that no longer holds MUST be marked **OBE**, which is short for "overcome by events", with
  the date and what overtook it. It stays in the list, so that nobody wonders where it went.
- An entry that might no longer hold SHOULD be measured again before anybody relies on it.

## Worth another look

Nothing here is needed for the game as it is. Each has a reason to come back to it.

| Idea | What it may bring | When | Rests on |
| --- | --- | --- | --- |
| Look around less often (#81) | Keeping the views that a change on the map cannot affect, as the Python engine does, saves 13% of the looks with 9 units and 24% with 36. More needs a new idea. | When something plays battles in bulk or tries many moves ahead, such as #50 or #68 | `battle/field.rs`, `sight.rs` |
| A build guided by a profile | 19%, with the overflow checks on | When there is a finished game to hand out | The hot loop in `sight.rs` |
| How bots choose | It was about a third of a battle between bots, most of it for comparing the tiles they could go to | When bots get smarter (#68), which makes this part grow | `bots.rs` |
| Loading without playing every order again (#72) | At most the time that a load takes: 7 milliseconds on average, 15 for the slowest of 600, and 46 for a battle over 80 turns | When battles get much longer, or a player notices | `Battle::replay` in `battle.rs` |

Not measured yet: the whole turn of the aliens as one wait, the laptop after the changes, memory on
Windows, and another memory allocator. The profile showed no sign that memory is a problem.

## Dry holes

These were tried or thought through. They SHOULD NOT be tried again while what they rest on is still
the same.

| Idea | What happened | Why | Rests on |
| --- | --- | --- | --- |
| `lto`, `codegen-units = 1`, `panic = "abort"`, code for one processor | 1% or less | The time goes into one loop in one library, with many branches and lookups. These options have little to work with. | The hot loop in `sight.rs` |
| No overflow checks | About 13% in a replay | A wrong number would change a battle without a word. A guided build gains more and keeps them. | The hot loop in `sight.rs`, and what we decided about wrong numbers |
| `#[inline]` on all the small functions in that loop | Nothing | The compiler already considered them. Only `#[inline(always)]` helps. | The hot loop in `sight.rs` |
| `#[inline(always)]` on all of them, and not just on three | Nothing more | The three are the ones that matter. | The hot loop in `sight.rs` |
| Threads for one battle | Not built | One look is too short to hand to another thread, see ADR0007. For many battles, run one on each processor. | `sight.rs`, and one battle being short |
| A faster Python engine | Not built | It is there to check the Rust engine, and simple code is a better witness. Once the browser game uses the Rust engine (#74), no player waits for it. | Python being the witness (ADR0003) |

One wrong idea is worth remembering too. Rust was slow with many units, and the obvious reason was
that it works out views again that Python remembers. That was a third of the time. The sorting that
nobody had thought of was half of it. **Measure before changing anything.**

## AMD against Graviton5

**We lease Graviton5 for everything.** Terry's rule is that AMD has to be faster by more than it costs more.
It costs 24% more, and is 5% faster in Rust and at most 21% faster in `check.py`. Only the dice alone beat
that, and no host is leased for them.

Measured on December 23, 2026, after ChaCha20 (#84), at commit `0a4583e`, with nothing else running and both
hosts freshly started. Both ran the same script at the same time, three rounds of everything, and played
the same battles.

| | Graviton5 | AMD |
| --- | --- | --- |
| Host | m9g.xlarge | m8a.xlarge |
| Price of an hour | $0.1957 | $0.2434, which is 24% more |
| Processor | Arm Neoverse-V3, 3.3 GHz | EPYC 9R45, up to 4.5 GHz |
| Processors | 4 whole cores | 4 whole cores |
| L2 and L3 cache | 8 and 48 MB | 4 and 16 MB |
| Memory | 16 GB | 16 GB |

Both have Linux 7.0.0-1021-aws, Rust 1.100.1 and Python 3.15.3. The prices and the clocks are from the
price list of AWS that day, on demand, for Linux in us-east-2, without the disk.

Averages of three runs. After ± is how far the highest and the lowest of them are apart. "20% faster"
means 20% more work in the same time. A lead that is not larger than both spreads counts as none.

| Work | Graviton5 | AMD | Who is faster |
| --- | --- | --- | --- |
| `check.py` | 138 s ± 1.8% | 114 s ± 1.7% | AMD by 21% |
| `check.py` after a change to the engine | 147 s ± 2.6% | 124 s ± 5.1% | AMD by 18% |
| Rust, one battle at a time | 101.1 a second ± 0.1% | 106.2 a second ± 0.5% | AMD by 5% |
| Rust, four at a time | 403 a second ± 0.1% | 424 a second ± 0.5% | AMD by 5% |
| **Rust, battles for a dollar** | 7.4 million ± 0.1% | 6.3 million ± 0.5% | **Graviton5 by 18%** |
| Python, a whole battle | 161 ms ± 1.0% | 137 ms ± 0.6% | AMD by 18% |
| Rust, make the map | 1.05 ms ± 4.1% | 1.07 ms ± 1.8% | Nobody |
| Rust, two bots play it to the end | 8.28 ms ± 0.9% | 7.80 ms ± 0.7% | AMD by 6% |
| Rust, load a battle before its last order | 7.59 ms ± 2.4% | 7.05 ms ± 0.7% | AMD by 8% |
| Rust, an order and the choices after it | 0.173 ms ± 0.7% | 0.163 ms ± 0.4% | AMD by 6% |
| Rust, bots play on 4,826 tiles | 46.3 ms ± 1.1% | 41.4 ms ± 0.5% | AMD by 12% |
| Rust, bots play with 36 units | 131.8 ms ± 0.1% | 126.3 ms ± 0.5% | AMD by 4% |
| Rust, bots play 80 turns | 69.6 ms ± 1.9% | 65.5 ms ± 0.7% | AMD by 6% |
| One roll of the dice, which is ChaCha20 | 9.39 ns ± 1.8% | 6.82 ns ± 0.5% | AMD by 38% |

- **Writing code:** AMD saves 24 seconds in every `check.py`. An hour costs 5 cents more, but one check
  costs about 0.8 cents on either host.
- **Long runs:** AMD would have to be 24% faster to make up for its price, and is 5% faster.
- **Measuring:** the spread does not decide. Graviton5 varies less in long runs of Rust alone, and AMD in
  most of the Rust times of `compare_speed.py`. Graviton5 stays because the older numbers here come from it.
- **Code for one processor only** (`target-cpu=native`) plays no faster on AMD and 0.3% faster on Graviton5.
  A roll of the dice even gets 48% slower with it on AMD. Nobody has looked into why.
- **The caches** seem to matter little. AMD has the smaller ones and leads most on the largest map.

What this does not show:

- It was one host of each kind. Another one may differ by more than three runs on the same one do.
- `check.py` and the Python times also compare how Python, Rust and the other tools were built for each
  processor.
- It says nothing about larger hosts, or about several agents who build at the same time.
- A c9g.xlarge has the processor of the m9g.xlarge with half the memory, for $0.1733. At the same speed, it
  would play 8.4 million battles for a dollar. Nobody has measured it.

The script and the small programs behind this are attached to #85.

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
