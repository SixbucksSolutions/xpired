# Handoff for #77: clean up the tests

**December 24, 2026**

> The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in [BCP 14](https://www.rfc-editor.org/bcp/bcp14) [[RFC2119](https://www.rfc-editor.org/info/rfc2119/)] [[RFC8174](https://www.rfc-editor.org/info/rfc8174/)] when, and only when, they appear in all capitals, as shown here.

This is for the architect who takes over #77. The card says what Terry wants, and its comments add what others
found. Here is only what they do not say. Everything else is in [AGENTS.md](../AGENTS.md) and
[handoff.md](handoff.md). Delete this file when #77 is done.

## What Terry allows

- **Terry authorizes up to 8 subagents at a time for #77, one level deep** (December 24, 2026). The architect
  MAY start them without asking again. They MUST NOT start agents of their own. They run at Opus/medium, as
  AGENTS.md says.
- Terry is fine with any reasonable decision, as long as it is written down and consistent. So nobody has to wait
  for an approval of the plan: put it on the card as a comment, and go on.
- The card needs an XL host with 16 processors. If `nproc` says less, ask Terry before you start. The keeper does
  the rest, and `ListAgents` shows its name.

## What Terry wants

In Terry's words: "Purge aggressively, update/strengthen as needed, add where we have gaps. Not looking for silly
code coverage metrics, but let's make sure we add tests where value is more than the work to write them".

So the question for every test is: which mistake would it find that nothing else finds? One that finds none goes.

## Where things stand

Measured on December 24, 2026, with 4 processors:

| Tests | How many | How long |
| --- | --- | --- |
| Python, in `tests` | 2,801, most of them one test with many inputs. 7,000 lines | 85 seconds |
| Rust, in `engine` and `engine/mediator` | 204, and 3 blocks of proptest. 6,200 lines | 21 seconds |
| Browser viewer, in `viewer/tests` | 1,060 lines | Not measured |
| `check.py`, with all of it and the comparisons | | 138 seconds |

- The slowest Python tests are those of `test_compare_fights.py`. Each builds one mistake into a copy and
  takes up to 13 seconds.
- [rules.md](rules.md) is new. It has every rule of a battle, and decides which sim engine is right. Two agents
  checked it against both sim engines, but **nobody has checked which of its rules have a test**.

## What we know is missing

1. **A rule that changes without a new `FORMAT`.** The card calls this a fatal mistake of ours. One saved battle
   guards against it, and only in Python. The first comment on the card says what to add.
2. **Rare rules.** These were tried by hand in both sim engines for `rules.md`, and may have no test:
   - A crate one tile beyond `wall_blast`, whose side still touches a tile within it
   - Cover from a crate on ground that is a little lower, and on ground that is much lower
   - A line that comes in over the top of a crate, which has no lid
   - Leaning beside a low wall that stands on a rim
   - A walk through a closed door with somebody unseen behind it, for both ways the door can swing
   - A path that comes back to where the unit started, and a diagonal step past a friend
   - A closed door at a high step
   - Two glass walls on one edge, which report the same damage
   - A grenade that kills the last unit on both sides
3. **Mistakes that both sim engines share.** Comparing them finds only what differs. Only a test of a written
   rule, or a third way to work something out as in `slow_sight.py`, finds the rest.
4. **Loading in Rust.** The limit of half a second is tested only for Python, on a few maps that somebody chose.
5. **The six results of [ADR0008](adr/0008-secret-seeds-and-chacha20.md).** The Rust half needs `ref.py`, which is
   only on #84. `check.py` does not look at the fingerprint of the 600 battles either.
6. **The sim engine in Rust opens no files and reads no clock.** That is a rule of
   [ADR0007](adr/0007-rust-for-the-wave-2-engine.md), and nothing checks it. Clippy can forbid functions and
   types.
7. **A glass wall with a cover of more than 0.** ADR0004 says that this MUST NOT happen. No sim engine refuses
   such a map.
8. **Links between documents.** `check.py` does not notice a broken one.

`experiments-0076.zip` on the card has the small programs behind point 2, and `links.py` for point 8. They are
quick experiments and not tests. `common.py` asks both sim engines the same question.

## How to split the work

By what is tested, and not by language: each rule has tests in Python and in Rust, and one agent has to see both.
Two agents MUST NOT change the same file at the same time.

| Part | Looks after |
| --- | --- |
| Sight | Lines, slopes, floors, leaning, `slow_sight.py` |
| Shots | Cover, chances, damage, glass, overwatch, weapons |
| Explosions | Grenades, arcs, buildings that fall |
| Movement | Paths, doors, turns, what a team knows |
| Maps | The generator, places, drawings, the map format |
| Saves | Recordings, `FORMAT`, the `SimMediator`, logs, old saves |
| Bots and server | Bots, `games.py`, `server.py`, what a person is sent |
| Viewer and tools | `viewer/tests`, the comparisons, `check.py`, links |

Each agent, for its part:

1. Lists which rules of `rules.md` have a test, in which language.
2. Makes mistakes on purpose in a copy, and notes which tests notice each. AGENTS.md says how to do that so
   that it means something. Look first whether a finished tool does it, such as `cargo-mutants` for Rust. Nobody
   has tried one here.
3. Deletes tests that notice nothing that others do not, strengthens weak ones, and adds the few that are
   worth it.
4. Reports what went, what came, and which mistakes still get through.

The architect reads every change. **Deleting a test is a claim that nothing is lost,** so ask for the mistake that
another test still catches.

## Traps

- **Say what a green test proves.** One here once turned a rule into a syntax error, and passed because an
  engine that stops also gives a different answer. Seven others passed after ChaCha20, or would have, without
  showing anything any more, because what they needed no longer came up with their seed.
- **A test can also fail for the right reason and look wrong.** If the sim engines disagree, or both break
  `rules.md`, follow [ADR0003](adr/0003-python-engine-as-witness.md#when-they-disagree). Do not bend the test.
- **Disk space.** Building Rust takes about 2 GB for each copy. The medium host had 27 GB free. Give each
  agent one folder for its builds, and delete it afterward.
- **Processors.** The timing test needs a quiet computer. Do not trust it while others build.
- **Another session's `git stash`.** All worktrees share it, so nobody uses it.

## What is out of scope

- How the game behaves. That explosions will spare what is behind something is #87, and the name of an unseen
  alien is #86. If a test shows another mistake in a rule, make a card or follow ADR0003.
- Comments in the code are #78, and tech debt is #79. A comment inside a test that you change anyway is fine.

## Done when

- Every rule in `rules.md` has a test that fails when the rule is broken, or the card says why it is not worth
  one.
- The eight points above are done, or the card says why not.
- `check.py` passes and is not slower than before on the same host.
- The card is in Ready For Review with a comment: how many tests went, stayed and came, which mistakes still get
  through, and what nobody tried.
