# How fast the two sim engines are

> The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in [BCP 14](https://www.rfc-editor.org/bcp/bcp14) [[RFC2119](https://www.rfc-editor.org/info/rfc2119/)] [[RFC8174](https://www.rfc-editor.org/info/rfc8174/)] when, and only when, they appear in all capitals, as shown here.

The sim engine in Rust plays a whole battle, from the seed to the winner, 16 times as fast as the one in Python:
10 milliseconds against 166.

Measured on December 24, 2026, at commit `5d28103`, on a cloud computer with 4 Arm Neoverse-V3 processors. To
measure again, close other programs and run `uv run python tests/compare_speed.py`. It takes about 2 minutes.

## Ordinary battles

Seeds 0 to 99, one at a time. Averages in milliseconds.

| Work | Python | Rust | Times as fast |
| --- | --- | --- | --- |
| Whole battle, from the seed to the winner | 166 | 10.2 | 16 |
| Make the map | 33 | 1.0 | 31 |
| Start the battle | 11 | 0.55 | 20 |
| Two bots play it to the end | 122 | 8.6 | 14 |
| Replay the recorded orders, without bots | 43 | 6.7 | 6.4 |

What a player waits for:

| Wait | Python average | Python slowest | Rust average | Rust slowest |
| --- | --- | --- | --- | --- |
| Load a battle before its last order | 49 | 81 | 7.6 | 13 |
| An order, and the choices after it | 1.8 | 35 | 0.18 | 1.6 |

These numbers are for the sim engines alone. The `SimMediator` also checks the file and makes a checksum of all
events when she loads, and nobody has measured that part by itself. The turn of the aliens is not measured by
itself either.

## Larger battles

One thing made larger, and nobody able to die. Replaying the recorded orders, in milliseconds:

| Battle | Python | Rust | Times as fast |
| --- | --- | --- | --- |
| 9 units, 10 turns, 671 tiles | 74 | 12 | 6.0 |
| 4,826 tiles | 208 | 18 | 11 |
| 36 units | 315 | 77 | 4.1 |
| 80 turns | 180 | 30 | 5.9 |

## Where the time goes

Almost all of a replay goes into working out what everybody sees after every step, and most of that into
following lines of sight. The sim engine in Rust forgets what each unit sees whenever the map changes. That is
simple, and fast enough.

The largest gain so far came from something nobody had suspected: after every step, all tiles in view were
sorted. With many units, that was half of the time. **Measure before changing anything.**

A host may not allow `perf`. A small program outside this repository works everywhere on Linux: it uses the
sim engine as a library, replays a recording for a few seconds, and samples itself with the crate
[pprof](https://crates.io/crates/pprof). It needs `debug = 1` in its release profile. Such a profile is good only
for large parts, because the compiler puts small functions into others.

## Compiler options

`cargo build` does not optimize at all, and is about 15 times slower than `cargo build --release`. Speed MUST be
measured with `--release`. It uses `opt-level = 3`, and 1, 2 and `s` are all slower.

**Overflow checks stay on.** A replay would be about 13% faster without them. But a sum that does not fit has to
stop the sim engine, and not change a battle without a word.

## Worth another look

Nothing here is needed for the game as it is. Each has a reason to come back to it. Files are in `engine/src`,
and the hot loop in `sight.rs` is `is_clear` with everything it calls.

| Idea | What it may bring | When | Rests on |
| --- | --- | --- | --- |
| Look around less often (#81) | Keeping the views that a change on the map cannot affect, as Python does, saves 13% of the looks with 9 units and 24% with 36. More needs a new idea. | When something plays battles in bulk or tries many moves ahead, such as #50 or #68 | `battle/battlefield.rs`, `sight.rs` |
| A build guided by a profile | 19%, with the overflow checks on. It takes a second build and a set of battles to learn from, on every kind of computer. | When there is a finished game to hand out | The hot loop in `sight.rs` |
| How bots choose | It was about a third of a battle between bots, most of it for comparing the tiles they could go to | When bots get smarter (#68), which makes this part grow | `bots.rs` |
| Loading without playing every order again (#72) | At most the time that a load takes, see above | When battles get much longer, or a player notices | `Battle::submit` in `battle.rs`, and `replay.rs` in the `SimMediator` |

Not measured yet: a laptop with the current code, memory on Windows, and another memory allocator.

## Dry holes

These were tried or thought through. They SHOULD NOT be tried again while what they rest on is still
the same.

| Idea | What happened | Why | Rests on |
| --- | --- | --- | --- |
| `lto`, `codegen-units = 1`, code for one processor | 1% or less | The time goes into one loop in one library, with many branches and lookups. These options have little to work with. | The hot loop in `sight.rs` |
| `panic = "abort"` | 1% or less | It is also forbidden, because the `SimMediator` has to catch a panic ([ADR0007](adr/0007-rust-for-the-wave-2-engine.md)). | The hot loop in `sight.rs` |
| No overflow checks | About 13% in a replay | A wrong number would change a battle without a word. A guided build gains more and keeps them. | The hot loop in `sight.rs`, and what we decided about wrong numbers |
| `#[inline]` on all the small functions in that loop | Nothing | The compiler already considered them. Only `#[inline(always)]` helps, and only on `pass_floors`. Without it there, a replay takes about 10% longer and a whole battle 8% (seeds 0 to 39, December 24, 2026). | The hot loop in `sight.rs` |
| `#[inline(always)]` on more of them | Nothing more | On Arm with Rust 1.100, the compiler already puts the other small functions into `is_clear` by itself. Two of them have it too, `Route::next` and `gets_out`, where it changes nothing. Nobody has checked that on amd64. | The hot loop in `sight.rs` |
| Threads for one battle | Not built | One look takes 0.05 to 0.1 milliseconds, which is too short to hand to another thread. For many battles, run one on each processor. | `sight.rs`, and one battle being short |
| A faster sim engine in Python | Not built | It is there to check the one in Rust, and simple code is a better witness. Once the browser game uses Rust (#74), no player waits for it. | Python being the witness ([ADR0003](adr/0003-python-engine-as-witness.md)) |

### When these lists go out of date

- Whoever rewrites a large part of the code that an entry rests on MUST look at that entry again.
- An entry that no longer holds MUST be marked **OBE**, which is short for "overcome by events", with
  the date and what overtook it. It stays in the list, so that nobody wonders where it went.
- An entry that might no longer hold SHOULD be measured again before anybody relies on it.

## AMD against Graviton5

**We lease Graviton5.** Terry's rule is that AMD has to be faster by more than it costs more. It costs 24% more,
and on December 23, 2026 it was not:

| Work | Graviton5, m9g.xlarge | AMD, m8a.xlarge | AMD is faster by |
| --- | --- | --- | --- |
| Rust, four battles at a time | 403 a second | 424 a second | 5% |
| Battles for a dollar | 7.4 million | 6.3 million | Graviton5 wins by 18% |
| Python, a whole battle | 161 ms | 137 ms | 18% |
| `check.py` | 138 s | 114 s | 21% |

Only a roll of the dice by itself gained more than the price, with 38%. AMD hosts are leased for tests alone,
because [random numbers have to agree on amd64 too](adr/0008-secret-seeds-and-chacha20.md).

This was one host of each kind, with three runs of everything. It says nothing about larger hosts. A
c9g.xlarge costs $0.1733 an hour instead of $0.1957, and has the same processor with half the memory. Nobody has
measured it. The full tables are in the history of this file, at commit `5d28103`, and the programs behind them
are attached to #85.
