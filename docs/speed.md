# How fast the two sim engines are

The sim engine in Rust plays a whole battle, from the seed to the winner, 16 times as fast as the one in Python:
10 milliseconds against 166. Both are fast enough today. This page has the measurements, and what we tried to make them
better. [How Xpired is built](architecture.md) says why there are two, and [the glossary](glossary.md) what our own words mean.

> The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in [BCP 14](https://www.rfc-editor.org/bcp/bcp14) [[RFC2119](https://www.rfc-editor.org/info/rfc2119/)] [[RFC8174](https://www.rfc-editor.org/info/rfc8174/)] when, and only when, they appear in all capitals, as shown here.

**Before you try to make something faster:** read [what may help](#worth-another-look) and
[what did not](#dry-holes). Then measure, and only then change something.

## How fast is fast enough?

**Loading a battle MUST take less than half a second,** also the longest one that the rules allow, because loading screens are
no fun. Loading plays every order again, so it is the slowest thing that a player ever waits for. A
[test](../tests/test_games.py) checks it for Python, and [another one](../tests/test_rust_saves.py) for Rust. Nothing else
has a limit so far.

## Ordinary battles

100 battles between two bots, with the seeds 0 to 99, one at a time. These are averages in milliseconds. A thousandth of a
second is one millisecond.

| Work | Python | Rust | Times as fast |
| --- | --- | --- | --- |
| Whole battle, from the seed to the winner | 166 | 10.2 | 16 |
| Make the map | 33 | 1.0 | 31 |
| Start the battle: get the map ready for questions, and let everybody look around once | 11 | 0.55 | 20 |
| Two bots play it to the end | 122 | 8.6 | 14 |
| Play the recorded orders again. No bot has to think here. | 43 | 6.7 | 6.4 |

In the last line, Rust wins by less. Most of that work is looking around. There Python has
[a clever way](adr/0005-sight-with-real-heights.md) to do it, while Rust does it the simple way, and that is probably why.

What a player waits for:

| Wait | Python average | Python slowest | Rust average | Rust slowest |
| --- | --- | --- | --- | --- |
| Load a battle in which only the last order is missing | 49 | 81 | 7.6 | 13 |
| Give an order, and get the list of what every unit can do next | 1.8 | 35 | 0.18 | 1.6 |

Loading takes a little longer than playing the orders again, because the file has to be read too. These numbers are for the
sim engines alone. In Rust, the `SimMediator` also checks the file and works out checksums when she loads. Nobody has measured
that part by itself, and the turn of the aliens is not measured by itself either.

**To measure again,** close other programs and run this. It takes about 2 minutes, and prints tables like these. Do it before
and after a change, on the same computer. A small difference can be chance, so run it again when you are not sure.

```bash
uv run python tests/compare_speed.py
```

The numbers here are from December 24, 2026, at commit `5d28103`, on a cloud computer with 4 processors of the kind Arm
Neoverse-V3. Yours will be different. How they compare with each other should be about the same.

## Larger battles

What happens when battles get larger? The first line is a small battle. Each other line has **one** thing made larger, and the
rest is the same. Nobody can die in these battles, so all of them last to the end. Playing the recorded orders again, in
milliseconds:

| Battle | Python | Rust | Times as fast |
| --- | --- | --- | --- |
| 9 units, 10 turns, 671 tiles | 74 | 12 | 6.0 |
| 7 times as many tiles: 4,826 | 208 | 18 | 11 |
| 4 times as many units: 36 | 315 | 77 | 4.1 |
| 8 times as many turns: 80 | 180 | 30 | 5.9 |

**Units cost the most.** With four times as many, there are four times as many who look around, and more to see for each. Seven
times the tiles cost Rust only half as much again, because nobody sees farther than before. Eight times the turns take only two
and a half times as long. Nobody has looked into why.

## Words you need for the rest

- **Profile.** A list of where a program spends its time. A tool makes it by stopping the program a few hundred times a second
  and writing down what it is doing. Do not guess instead: everybody guesses wrong.
- **Hot loop.** The small piece of code that runs again and again, and takes most of the time. Making anything else faster
  hardly matters. Ours is in [`sight.rs`](../engine/src/sight.rs), in the function `is_clear` and what it calls. It
  follows one line from the eyes of a unit to a tile, and says whether anything is in the way. That happens for hundreds of
  tiles whenever somebody looks around.
- **Inlining.** Calling a function costs a little time. The compiler can copy the body of a small function into the place that
  calls it, and then there is no call any more. It decides by itself where that is worth it. `#[inline]` in Rust asks it to
  consider that, and `#[inline(always)]` makes it do it.
- **Overflow.** A sum that does not fit into its type, such as 255 + 1 in a `u8`.

## Where the time goes

When a battle is played again, there are no bots who think. Then almost all of the time goes into working out what everybody sees
after every step, and most of that into following lines of sight in the hot loop.

The sim engine in Rust remembers what each unit saw when it last looked. When only one unit has moved, only that one has to
look again. But when anything on the map changes, such as a door that opens, it forgets all of it and everybody looks again.
That is simple, and fast enough.

**Our largest gain came from something that nobody had suspected.** After every step, the tiles that a whole team sees were put
into one list, and that list was sorted. With many units, the sorting was half of the time! A profile showed it. Now there is
one bit for each tile of the map, 1 for "in view" and 0 for "not in view". Nothing has to be sorted, because the bits are in order
already. And one operation, `|`, puts the views of two units together, for 64 tiles at once:

```text
One soldier sees         0 1 1 0 0 0
Another one sees         0 0 1 0 1 0
The team sees (|)        0 1 1 0 1 0
```

 `Tiles` in
[`battlefield.rs`](../engine/src/battle/battlefield.rs) explains it. **So measure before you change anything.**

**How to make a profile.** On Linux, run this in the folder `engine`. It plays a battle again for 10 seconds, and looks about 200
times a second at what is running:

```bash
cargo run --profile profiling --example profile
```

It prints this and about 35 lines more, from December 26, 2026:

```text
72 orders, played again 811 times
12335 microseconds each time, 1990 samples

Itself  With calls  Function
   40%         66%  sight::is_clear
   19%         19%  <battle::terrain_grid::TerrainGrid>::sides
    7%         14%  sight::leans
```

So 40% of the time went into `is_clear` itself, and 66% into `is_clear` and everything that it called. To play another battle, put a
recording after `--`, such as `-- tests/recordings/rough-119.jsonl`. It has to be in today's `FORMAT`. The program is in
[`engine/examples/profile`](../engine/examples/profile/linux.rs), and uses the crate [pprof](https://crates.io/crates/pprof).

What you have to know to read it:

- **Some functions are missing,** because the compiler has inlined them. Their time is in the function around them. To see such a function
  by itself, put `#[inline(never)]` on it for one run. That can make everything a little slower, so take it out again.
- **Names of iterators are long,** and cut off after 120 letters. `sight::visible_from::{closure#0}` is the first closure in `visible_from`.
- **The numbers are not exact.** The next run can say 38% where this one says 40%. For a small difference between two versions, use
  [`compare_speed.py`](#ordinary-battles) instead.
- **`--profile profiling` matters.** It is `--release` with the whole names of all functions. Without either, the code is not made fast, and
  the time goes to other places.
- **Bots do not think here,** and making the map does not count either, because only the recorded orders are played again.

On your own Linux computer, [perf](https://perf.wiki.kernel.org/) can tell you more, such as which line takes the time. Many cloud computers
do not allow it. The program here does not work on Windows.

## Compiler options

**Always measure with `--release`.** `cargo build` without it does not make the code fast at all, so that it is ready sooner.
The result is about 15 times slower. So speed MUST be measured with `--release`.

How hard the compiler tries is `opt-level`. We use 3, the highest. 1, 2 and `s`, which wants a small program, are all slower.

**Overflow checks stay on.** Usually Rust checks for overflow only without `--release`. In the finished program, 255 + 1 in a
`u8` would then quietly be 0. We keep the check there too. Playing a battle again would be about 13% faster without it. But a
sum that does not fit has to stop the sim engine, and not change a battle without a word.

**Names and lines for the log cost no speed.** `debug = "line-tables-only"` puts them into the finished program, so that a crash in a
log says where it was. The program gets 6 times as large on Linux, and the code that plays a battle stays the same.

**A difference of 1% or 2% can mean nothing,** even when it comes back in every run. The processor likes some addresses in memory
better than others, and any change can move the hot loop to another one. We moved the same code by a few bytes, four times. Playing a
battle again then took between 6.71 and 6.85 milliseconds, with nothing else changed.

## How to read the next two lists

Each idea **rests on** some code, or on something that we decided. As long as that stays the same, so does what the list says.
When it changes, the idea has to be looked at again:

- Whoever rewrites a large part of the code that an entry rests on MUST look at that entry again.
- An entry that no longer holds MUST be marked **OBE**, which is short for "overcome by events", with
  the date and what overtook it. It stays in the list, so that nobody wonders where it went.
- An entry that might no longer hold SHOULD be measured again before anybody relies on it.

Files are in `engine/src`.

## Worth another look

Nothing here is needed for the game as it is. Each may be worth it one day.

| Idea | What it may bring | When | Rests on |
| --- | --- | --- | --- |
| **Look around less often (#0081).** When a door opens in the west, a unit in the far east sees the same as before, and could keep its view. Python does that. | It would save 13 of 100 looks with 9 units, and 24 with 36. For more, somebody needs a new idea. | When something plays very many battles, or tries many moves ahead before it chooses, such as #0050, which looks for the most exciting battles overnight, or #0185, which is about smarter bots | `battle/battlefield.rs`, `sight.rs` |
| **Let the compiler learn from a profile.** First, build a version that counts which code runs how often, and play some battles with it. Then build again, and the compiler uses those numbers. This is called [profile-guided optimization](https://en.wikipedia.org/wiki/Profile-guided_optimization). | 19%, with the overflow checks on. But every build takes twice as long, on every kind of computer. | When there is a finished game to hand out | The hot loop in `sight.rs` |
| **Make bots choose faster** | About 2 of the 8.6 milliseconds in which two bots play a battle, by the first table. An older measurement said a third. Most of it is comparing the tiles that a unit could go to. | When bots get smarter, which makes this part grow | `bots.rs` |
| **Load without playing every order again (#0072),** by saving how the battle stands now and then | At most the time that loading takes, which is in the second table above | When battles get much longer, or a player notices | `Battle::submit` in `battle.rs`, and `replay.rs` in the `SimMediator` |

Not measured yet: a laptop with the current code, how much memory it takes on Windows, and another memory allocator, which is
the part of a program that hands out memory for every `Vec` and `Box`.

## Dry holes

A dry hole is what you get when you drill for oil and find none. We tried these or thought them through, and they led nowhere.
They SHOULD NOT be tried again while what they rest on is still the same.

| Idea | What happened | Why | Rests on |
| --- | --- | --- | --- |
| **More work for the compiler.** Two settings in `Cargo.toml`, `lto` and `codegen-units = 1`, let it look at more of the program at once. Another one lets it use everything that one special kind of processor can do. | 1% or less | These help when the time is spread over many functions, or when a processor can do the same calculation for a whole row of numbers at once. Our time goes into one loop that asks "is there a wall?" at every step, and the next step depends on the answer. | The hot loop in `sight.rs` |
| **`panic = "abort"`,** with which a mistake ends the program at once | 1% or less | It is also forbidden, because the `SimMediator` has to catch a panic ([ADR0007](adr/0007-rust-for-the-wave-2-engine.md#what-follows-for-our-code)). | The hot loop in `sight.rs`, and ADR0007 |
| **No overflow checks** | About 13% when a battle is played again | A wrong number would change a battle without a word. Letting the compiler learn from a profile gains more, and keeps them. | The hot loop in `sight.rs`, and what we decided about wrong numbers |
| **`#[inline]`** on all the small functions in the hot loop | Nothing | The compiler had already considered them. Only `#[inline(always)]` helps, which the next line is about, and it is needed only on `pass_floors`, which asks whether a line goes through a floor. Without it there, playing a battle again takes about 10% longer and a whole battle 8% (seeds 0 to 39, December 24, 2026). | The hot loop in `sight.rs` |
| **`#[inline(always)]`** on more of them | Nothing more | On Arm with Rust 1.100, the compiler already puts the other small functions into `is_clear` by itself. Two of them have it too, `Route::next` and `gets_out`, where it changes nothing. Nobody has checked that on the processors of Intel and AMD, so it is still there. | The hot loop in `sight.rs` |
| **Several threads for one battle,** so that several units look around at the same time | Not built | One look takes 0.05 to 0.1 milliseconds. To hand work to another thread and wait for it takes time too, and here it would eat up what we gain. To play many battles, run one on each processor. | `sight.rs`, and one battle being short |
| **A faster sim engine in Python** | Not built | Python is there to check the one in Rust, and simple code is better at that. Once the browser game uses Rust (#0074), no player waits for it. | Python being the witness ([ADR0003](adr/0003-python-engine-as-witness.md)) |

## AMD against Graviton5

You need this only when somebody asks which computers we should rent for our work. It says nothing about the game.

We rent computers in the cloud of Amazon, by the hour. Amazon has two kinds that matter to us: some with **Graviton5**, its own
processor of the Arm kind, and some with a processor of **AMD**. Programs have to be built for one kind or the other, and a
processor from Intel runs what is built for AMD.

**We rent Graviton5.** Terry's rule: AMD costs 24% more, so it has to be more than 24% faster. On December 23, 2026, it was
not:

| Work | Graviton5, m9g.xlarge | AMD, m8a.xlarge | AMD is faster by |
| --- | --- | --- | --- |
| Rust, four battles at a time | 403 a second | 424 a second | 5% |
| Python, a whole battle | 161 ms | 137 ms | 18% |
| `check.py` | 138 s | 114 s | 21% |

For one dollar, Graviton5 plays 7.4 million battles in Rust, and AMD 6.3 million. Only one thing gained more than the price:
rolling dice and nothing else was 38% faster on AMD. But that is a tiny part of a battle. We rent AMD computers for tests alone,
because [random numbers have to be the same there too](adr/0008-secret-seeds-and-chacha20.md#when-the-random-numbers-change).

This was one computer of each kind, with three runs of everything. It says nothing about larger ones. A
c9g.xlarge costs $0.1733 an hour instead of $0.1957, and has the same processor with half the memory. Nobody has
measured it. The full tables are in the history of this file, at commit `5d28103`, and the programs behind them
are attached to #0085.
