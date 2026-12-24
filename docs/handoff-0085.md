# Handoff for #85: AMD against Graviton5

**December 23, 2026**

> The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in [BCP 14](https://www.rfc-editor.org/bcp/bcp14) [[RFC2119](https://www.rfc-editor.org/info/rfc2119/)] [[RFC8174](https://www.rfc-editor.org/info/rfc8174/)] when, and only when, they appear in all capitals, as shown here.

This is for the architect who takes over #85. The card says what to measure and when it is done. Here is
only what the card does not say. Everything else is in [handoff.md](handoff.md). Delete this file when #85
is done.

## Where things stand

- #85 is In Progress, and nothing is measured on AMD yet. #84 waits for Terry's review.
- The results are known to be the same on both: at commit `8d357c1`, whose files are those of `31dce3b`, the
  600 battles have the fingerprint `9a18c7b4d55a1ecf` on Linux/arm64, Linux/amd64 and Windows/amd64. So this
  card is about speed only.
- `docs/speed.md` is older than ChaCha20. Its tables stay as a record of their day, and both hosts have to be
  measured again.

## The two hosts

| | arm64, where the architect works | amd64 |
| --- | --- | --- |
| Host | m9g.xlarge | m8a.xlarge |
| Processor | Graviton5, Arm Neoverse-V3 | AMD EPYC 9R45 |
| Processors, and threads for each core | 4, and 1 | 4, and 1 |
| L2 cache, all together | 8 MB | 4 MB |
| L3 cache | 48 MB | 16 MB |
| Lease until, in US/Eastern | December 24, 1:21am | December 24, 9:03pm |

- **Your own lease ends first.** Ask the keeper to renew it before 1:21am if #85 is not done by then.
- **Commands get onto the amd64 host only through the keeper.** Send it a script, or a commit and a command.
  It runs that over ssh and sends you the output. The repository is there in `~/xpired`, with uv, cargo and
  node.
- **The keeper touches the lease of the amd64 host every 20 minutes** with one short ssh connection, because a
  lease without a sign of life for an hour is released. Tell the keeper when a measurement starts and ends,
  so that it can pause. A pause MUST stay under an hour. For longer work, `agentspace-touch -- COMMAND` gives
  the sign of life on the host itself.
- Terry gave both hosts to the architect of Xpired: nobody else may run anything on them. The keeper starts
  and stops them, and holds the leases.
- **Terry offers a restart of both right before a measurement**, so that they start out equal. The keeper does
  it by giving both leases back and taking new ones. It ends your session and everything that runs on your
  host. The session goes on when the keeper sends it a message or somebody opens it in the app. So commit and
  push first, and write down where you are.
- `systemctl list-timers` shows what may start by itself. `agentspace-idle.timer` runs every 5 minutes.

## The plan that Terry approved

Terry approved it on December 23, with a restart of both hosts right before the measurement.

- Branch `p3/pepsi` has `bench`, which is never merged: `run.sh` and two small programs in Rust. It is checked
  out in `~/pepsi` on both hosts, next to `~/xpired` with `main`.
- `run.sh prepare` builds and tries everything. `run.sh measure` does the real thing in about an hour:
  a first `check.py` that does not count, and then three rounds of everything. What it finds goes to
  `~/pepsi-results`, in a folder for each processor. `progress.txt` there ends with "Done".
- `battles` plays with the Rust engine alone, on 1 or 4 processors. `compare_speed.py` also has Python at work,
  most of the time, so its full host says little about long runs in Rust.
- After the restart: `cd ~ && agentspace-touch -- ~/pepsi/bench/run.sh measure`, on both hosts at the same
  time. The architect starts it on arm64, and the keeper on amd64. Nobody does anything else until both are
  done.

What decides was settled before anything was measured. For writing code, it is how long `check.py` takes. For
long runs of many battles, it is battles for a dollar. For measuring, it is the smallest spread.

Prices from the price list of AWS on December 23, on demand, for Linux in us-east-2: $0.19568 an hour for
m9g.xlarge and $0.24344 for m8a.xlarge. AMD has to be more than 24.4% faster to win on battles for a dollar.
The same list says 3.3 GHz for Graviton5 and "up to 4.5 GHz" for the EPYC 9R45.

## What has to be the same on both

- The commit, and `rustc -vV`: 1.100.1 with LLVM 23.1.5 on the arm64 host. The repository does not pin a
  version of Rust, so compare it before anything else.
- Python 3.15.3, as `uv` installs it. It is a build of its own for each processor, made with a profile. So the
  column for Python compares two processors and two builds. The one for Rust is what the card asks about.
- `uname -r`. Both hosts have 4 whole cores, so `--processes 4` is fair. The caches are not the same: Graviton5
  has twice the L2 and three times the L3. The engine is small (about 6 MB of memory for 100 battles), so
  look at the large battles, where that could show.

## How to measure

- **Nothing else may run, no subagents either.** A measurement on one host does not disturb the other, so
  both can run at the same time.
- Build first and measure after that: `cargo build --release --locked --workspace` in `engine`.
- `tests/compare_speed.py --save FILE` writes the processor, the kernel and the commit into the file.
  `--compare` takes the files of two hosts just as well as those of two commits. Its lines have to come from
  the same battles, and it says so when they do not.
- Three runs on each host, and more if they differ by more than the two processors do. Say how much they
  differ. A difference that is smaller than that is none.
- **ChaCha20 alone** is not in any tool of ours. The card expects a large difference from vector
  instructions. That was before #84 chose plain code, which uses none, so the compiler decides now. A small
  program outside the repository measures it, with the engine as a library and the same release profile. It
  gave 9.51 to 9.52 nanoseconds for a roll in five runs on the arm64 host:

  ```toml
  [package]
  name = "rolls"
  version = "0.0.0"
  edition = "2024"
  [dependencies]
  xpired-engine = { path = "/home/ubuntu/xpired/engine" }
  [profile.release]
  overflow-checks = true
  ```

  ```rust
  use std::{hint::black_box, time::Instant};
  use xpired_engine::{seed::Seed, seeded_random::{Purpose, SeededRandom}};

  fn main() {
      const ROLLS: u32 = 50_000_000;
      for _ in 0..5 {
          let mut random = SeededRandom::new(Seed::from(7), Purpose::Battle);
          let start = Instant::now();
          let mut sum = 0_i64;
          for _ in 0..ROLLS {
              sum += i64::from(random.roll(black_box(1), black_box(100)));
          }
          let nanoseconds = start.elapsed().as_secs_f64() * 1e9 / f64::from(ROLLS);
          println!("{nanoseconds:.2} ns for a roll, sum {sum}");
      }
  }
  ```

  The sum has to be 2524980334 on both. A battle rolls about 30 times and a map about 2,000 times, so this
  hardly matters for the game: it is a fact about the processors.
- **Code for one processor:** `RUSTFLAGS="-C target-cpu=native"` with a `CARGO_TARGET_DIR` of its own, so
  that the usual build stays. `compare_speed.py` always starts the usual one, so look at how
  `tests/rust_engine.py` finds the program. The results MUST stay the same with it.
- **`check.py`:** the first run also builds, so it does not count. Measure one after a change to a file in
  `engine/src` as well, because that is what somebody who works on the engine waits for.
- **The price of an hour** has to come from the price list of AWS on the day, for on-demand and in the region
  of the hosts. Do not take it from memory.

## Numbers of the arm64 host after ChaCha20

One run with seeds 0 to 99 and one process, with nothing else running. It is there to check a new setup, and
does not replace the three runs. Averages in milliseconds:

| Work | Python | Rust |
| --- | --- | --- |
| Make the map | 32.6 | 1.03 |
| Start the battle | 11.2 | 0.55 |
| Two bots play it to the end | 122.8 | 8.56 |
| Replay the recorded orders | 43.6 | 6.71 |
| Load a battle before its last order | 49.2 | 7.56 |
| An order and the choices after it | 1.82 | 0.17 |

`check.py` took 2 minutes and 14 seconds, with everything built except for what had just changed.

## Working with Terry

- Terry thinks highly of Graviton5 and expects that AMD may be a beast. That is a reason to measure it with
  care, and not an answer. If AMD wins, say so plainly.
- Tell Terry in a few sentences how you will measure and what could make it unfair, before the long runs.
- Terry prefers subagents only where work is easy to split. Here, hardly any of it is.
