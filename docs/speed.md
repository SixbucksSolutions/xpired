# How fast the two sim engines are

The sim engine in Rust plays a whole battle, from the seed to the winner, 16 times as fast as the one in Python:
10 milliseconds against 162. Both are fast enough today. This page has the measurements, and what we tried to make them
better. [How Xpired is built](architecture.md) says why there are two, and [the glossary](glossary.md) what our own words mean.

> The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in [BCP 14](https://www.rfc-editor.org/bcp/bcp14) [[RFC2119](https://www.rfc-editor.org/info/rfc2119/)] [[RFC8174](https://www.rfc-editor.org/info/rfc8174/)] when, and only when, they appear in all capitals, as shown here.

**Before you try to make something faster:** read [what may help](#worth-another-look) and
[what did not](#dry-holes). Then measure, and only then change something.

## How fast is fast enough?

**Loading a battle MUST take less than half a second,** also the longest one that the rules allow, because loading screens
are no fun. Loading plays every order again, so it is the slowest thing that a player ever waits for. A
[test](../tests/test_rust_saves.py) checks it for Rust, which is what the game runs on. For Python there is no limit, because
no player waits for it.

## Ordinary battles

100 battles between two bots, with the seeds 0 to 99, one at a time. These are averages in milliseconds. A thousandth of a
second is one millisecond.

| Work | Python | Rust | Times as fast |
| --- | --- | --- | --- |
| Whole battle, from the seed to the winner | 162 | 10.0 | 16 |
| Make the map | 33 | 1.0 | 33 |
| Start the battle: get the map ready for questions, and let everybody look around once | 11 | 0.53 | 21 |
| Two bots play it to the end | 119 | 8.5 | 14 |
| Play the recorded orders again. No bot has to think here. | 42 | 6.8 | 6.2 |

In the last line, Rust wins by less. Most of that work is looking around. There Python has
[a clever way](adr/0005-sight-with-real-heights.md) to do it, while Rust does it the simple way, and that is probably why.

How long it takes to load a battle and to give an order, in the sim engines alone:

| Wait | Python average | Python slowest | Rust average | Rust slowest |
| --- | --- | --- | --- | --- |
| Load a battle in which only the last order is missing | 48 | 83 | 7.7 | 16 |
| Give an order, and get the list of what every unit can do next | 1.8 | 38 | 0.17 | 1.6 |

Loading takes a little longer than playing the orders again, because the file has to be read too.
[What a player waits for](#what-a-player-waits-for) has the same with the `SimMediator`.

**To measure again,** close other programs and run this. It takes about 2 minutes, and prints tables like these. Do it before
and after a change, on the same computer. A small difference can be chance, so run it again when you are not sure.

```bash
uv run python tests/compare_speed.py
```

The numbers on this page are from December 26, 2026, at commit `ee8a917`, on a cloud computer with 16 processors of the kind
Arm Neoverse-V3 (m9g.4xlarge), unless another day is beside them. We measured three times, and most averages of Rust came out
within 2% of each other. Yours will be different. How they compare with each other should be about the same.

## Larger battles

What happens when battles get larger? The first line is a small battle. Each other line has **one** thing made larger, and the
rest is the same. Nobody can die in these battles, so all of them last to the end. Playing the recorded orders again, in
milliseconds:

| Battle | Python | Rust | Times as fast |
| --- | --- | --- | --- |
| 9 units, 10 turns, 671 tiles | 70 | 12.5 | 5.6 |
| 7 times as many tiles: 4,826 | 203 | 18.5 | 11 |
| 4 times as many units: 36 | 306 | 77 | 4.0 |
| 8 times as many turns: 80 | 172 | 31 | 5.6 |

**Units cost the most.** With four times as many, there are four times as many who look around, and more to see for each. Seven
times the tiles cost Rust only half as much again, because nobody sees farther than before. Eight times the turns take only two
and a half times as long. Nobody has looked into why.

## What a player waits for

The game in Unreal never asks the sim engine itself. It asks the [`SimMediator`](glossary.md#simmediator), through the
[Adapter](glossary.md#adapter). These are the same 100 battles again, with a person for the soldiers and a bot for the aliens, in
milliseconds. In the last two columns, the saves are in memory and not on a disk, which shows how much of the time goes to the disk:

| Wait for the `SimMediator` | Average | Slowest | Average without a disk | Slowest without a disk |
| --- | --- | --- | --- | --- |
| Start a new battle, with its map and its first save | 5.3 | 7.5 | 1.8 | 2.8 |
| Give an order that does not end the turn | 3.7 | 7.1 | 0.32 | 1.4 |
| End the turn, and let the bot play the whole turn of the aliens | 4.7 | 9.1 | 1.3 | 5.7 |
| Load a battle that is over | 7.4 | 15 | 7.3 | 15 |

**Most of an order is waiting for the disk.** She saves after every order, and waits until the save is really there. That took a
bit more than 3 milliseconds here. It depends on the disk, and nobody has measured it on Terry's computer.

**The longest battles load in time.** The limit is 500 milliseconds, and the longest one took 154. It has 9 units who walk as
far as they can for 20 turns, on hills and with more floors on every building. In a battle on the same map in which two of
the three buildings collapse, it is 81.

### What the game asks for to draw

The game waits for each of these answers before it draws the next picture. At 60 pictures per second, there are 16.7
milliseconds for each, and at 100 there are 10. These are times in the finished library of the Adapter, in milliseconds.
"Longest" is that battle in its last turn, and "large map" has 4,826 tiles. Our own maps have between 500 and 752.

| Request | When the game asks | Average | Slowest in 100 battles | Longest | Large map |
| --- | --- | --- | --- | --- | --- |
| `scene`: everything there is to draw | After a battle is started or loaded | 0.43 | 0.76 | 0.90 | 3.6 |
| `click`: which order a click means | For a click. While the player aims a grenade, also whenever the mouse reaches another thing | 0.33 | 0.62 | 0.73 | 2.8 |
| `preview`: what a grenade would do | Right after such a `click`, if somebody can throw there | 0.03 | 0.12 | 0.05 | 0.22 |
| `changes` after one order | After every order | 0.71 | 2.0 | 2.0 | 13 |
| `changes` after the turn of the aliens | After the player ends a turn | 1.0 | 2.8 | 6.3 | 16 |

**It asks for none of them in every picture.** A click that gives an order takes 4.7 milliseconds on average: `click`, the
order with its save, and `changes`. That is 28% of the time for one picture at 60 per second, and 47% at 100. The game has to
read the JSON after that, which is not in these numbers.

**`changes` takes the longest, because it compares the whole scene again after every event.** So it takes longer with more
events, and with more on the map. About a third of its time goes into the question which walls and crates are in view, and
more than half into finding what is different. In `scene`, it is mostly the work of getting the map ready and of going
through all events.

`tests/test_rust_saves.py` measures the longest battles, and fails above a limit. The programs for these two tables are attached to #0187.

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
72 orders, played again 816 times
12262 microseconds each time, 1991 samples

Itself  With calls  Function
   38%         63%  sight::is_clear
   18%         18%  <battle::terrain_grid::TerrainGrid>::sides
    7%         14%  sight::leans
```

So 38% of the time went into `is_clear` itself, and 63% into `is_clear` and everything that it called. It is about the same
with 36 units (40% and 66%), and more in the longest battle (46% and 72%). To play another battle, put a recording after
`--`, such as `-- tests/recordings/rough-119.jsonl`. It has to be in today's `FORMAT`. The program is in
[`engine/examples/profile`](../engine/examples/profile/linux.rs), and uses the crate [pprof](https://crates.io/crates/pprof).

What you have to know to read it:

- **Some functions are missing,** because the compiler has inlined them. Their time is in the function around them. To see such a function
  by itself, put `#[inline(never)]` on it for one run. That can make everything a little slower, so take it out again.
- **Names of iterators are long,** and cut off after 120 letters. `sight::visible_from::{closure#0}` is the first closure in `visible_from`.
- **The numbers are not exact.** The next run can say 40% where this one says 38%. For a small difference between two versions, use
  [`compare_speed.py`](#ordinary-battles) instead.
- **`--profile profiling` matters.** It is `--release` with the whole names of all functions. Without either, the code is not made fast, and
  the time goes to other places.
- **Bots do not think here,** and making the map does not count either, because only the recorded orders are played again.

On your own Linux computer, [perf](https://perf.wiki.kernel.org/) can tell you more, such as which line takes the time. Many
cloud computers do not allow it. The program here does not work on Windows.

## Compiler options

**Always measure with `--release`.** `cargo build` without it does not make the code fast at all, so that it is ready sooner.
The result was about 15 times slower on December 24, 2026. So speed MUST be measured with `--release`.

How hard the compiler tries is `opt-level`. We use 3, the highest. 1, 2 and `s`, which wants a small program, were all slower
on December 23, 2026.

**Overflow checks stay on.** Usually Rust checks for overflow only without `--release`. In the finished program, 255 + 1 in a
`u8` would then quietly be 0. We keep the check there too. Loading an ordinary battle would be about 13% faster without it,
and the longest one 18%. But a sum that does not fit has to stop the sim engine, and not change a battle without a word.

**Names and lines for the log cost no speed.** `debug = "line-tables-only"` puts them into the finished program, so that a
crash in a log says where it was. On December 24, 2026, the program got 6 times as large on Linux, and the code that plays a
battle stayed the same.

**A difference of 1% or 2% can mean nothing,** even when it comes back in every run. The processor likes some addresses in
memory better than others, and any change can move the hot loop to another one. We moved the same code by a few bytes, four
times, on December 24, 2026. Playing a battle again then took between 6.71 and 6.85 milliseconds, with nothing else changed.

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
| **Look around less often (#0081).** When a door opens in the west, a unit in the far east sees the same as before, and could keep its view. Python does that. | It would save 13 of 100 looks with 9 units, and 24 with 36 (December 24, 2026). For more, somebody needs a new idea. | When something plays very many battles, or tries many moves ahead before it chooses, such as #0050, which looks for the most exciting battles overnight, or #0185, which is about smarter bots | `battle/battlefield.rs`, `sight.rs` |
| **Let the compiler learn from a profile.** First, build a version that counts which code runs how often, and play some battles with it. Then build again, and the compiler uses those numbers. This is called [profile-guided optimization](https://en.wikipedia.org/wiki/Profile-guided_optimization). | 19%, with the overflow checks on (December 23, 2026). But every build takes twice as long, on every kind of computer. | When there is a finished game to hand out | The hot loop in `sight.rs` |
| **Make bots choose faster** | About 1.7 of the 8.5 milliseconds in which two bots play a battle, by the first table. An older measurement said a third. Most of it is comparing the tiles that a unit could go to. | When bots get smarter, which makes this part grow | `bots.rs` |
| **Load without playing every order again (#0072),** by saving how the battle stands now and then | At most the time that loading takes, which is in [the table for the `SimMediator`](#what-a-player-waits-for) | When battles get much longer, or a player notices | `Battle::submit` in `battle.rs`, and `replay.rs` in the `SimMediator` |
| **Do not wait for the disk after an order.** Answer first, and let another thread write the save. | A bit more than 3 of the 3.7 milliseconds of an order here. But the player would hear one order later that a save did not work, and a crash of the computer could cost the last order. | When an order takes too long on Terry's computer. Measure that first. | `save` and `replace_save` in `open_battle.rs`, and `order` in `mediator.rs`, all in the `SimMediator` |
| **Compare less for `changes`.** Only about one event in four changes what is in view or what stands on the map, and only then do tiles, walls and crates have to be compared. | Up to two thirds of `changes`, which is about 0.5 milliseconds after an ordinary order and 4 after a turn in the longest battle. That is an estimate. But then the scene has to know what each kind of event can change, and somebody can forget one. | When maps get several times larger, or turns have many more events | `showing.rs` and `look_at_things` in `story.rs`, in `engine/scene/src` |

Not measured yet: a laptop with the current code, how much memory it takes on Windows, and another memory allocator, which is
the part of a program that hands out memory for every `Vec` and `Box`.

## Dry holes

A dry hole is what you get when you drill for oil and find none. We tried these or thought them through, and they led nowhere.
They SHOULD NOT be tried again while what they rest on is still the same.

| Idea | What happened | Why | Rests on |
| --- | --- | --- | --- |
| **More work for the compiler.** Two settings in `Cargo.toml`, `lto` and `codegen-units = 1`, let it look at more of the program at once. Another one lets it use everything that one special kind of processor can do. | 1% or less (December 23, 2026) | These help when the time is spread over many functions, or when a processor can do the same calculation for a whole row of numbers at once. Our time goes into one loop that asks "is there a wall?" at every step, and the next step depends on the answer. | The hot loop in `sight.rs` |
| **`panic = "abort"`,** with which a mistake ends the program at once | 1% or less (December 23, 2026) | It is also forbidden, because the `SimMediator` has to catch a panic ([ADR0007](adr/0007-rust-for-the-wave-2-engine.md#what-follows-for-our-code)). | The hot loop in `sight.rs`, and ADR0007 |
| **No overflow checks** | 13% for an ordinary battle that is loaded, and 10% to 18% for others | A wrong number would change a battle without a word. Letting the compiler learn from a profile gains more, and keeps them. | The hot loop in `sight.rs`, and what we decided about wrong numbers |
| **`#[inline]`** on all the small functions in the hot loop | Nothing | The compiler had already considered them. Only `#[inline(always)]` helps, which the next line is about, and it is needed only on `pass_floors`, which asks whether a line goes through a floor. Without it there, loading a battle takes 5% to 8% longer. It was about 10% for playing one again on December 24, 2026, with Rust 1.100. | The hot loop in `sight.rs` |
| **`#[inline(always)]`** on more of them | Nothing more | On Arm with Rust 1.101, the compiler already puts the other small functions into `is_clear` by itself. Two of them have it too, `Route::next` and `gets_out`, where it changes nothing. Nobody has checked that on the processors of Intel and AMD, so it is still there. | The hot loop in `sight.rs` |
| **Several threads for one battle,** so that several units look around at the same time | Not built | One look took 0.05 to 0.1 milliseconds on December 24, 2026. To hand work to another thread and wait for it takes time too, and here it would eat up what we gain. To play many battles, run one on each processor. | `sight.rs`, and one battle being short |
| **A faster sim engine in Python** | Not built | Python is there to check the one in Rust, and simple code is better at that. No player waits for it. | Python being the witness ([ADR0003](adr/0003-python-engine-as-witness.md)) |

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
