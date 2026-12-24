# Handoff for #78: clean up what we write about the code

**December 24, 2026**

> The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in [BCP 14](https://www.rfc-editor.org/bcp/bcp14) [[RFC2119](https://www.rfc-editor.org/info/rfc2119/)] [[RFC8174](https://www.rfc-editor.org/info/rfc8174/)] when, and only when, they appear in all capitals, as shown here.

This is for the architect who takes over #78. The card says what Terry wants. Here is only what it does not say.
Everything else is in [AGENTS.md](../AGENTS.md) and [handoff.md](handoff.md). Delete this file when #78 is done.

## What Terry wants

In Terry's words, on the card: "Wrong/misleading/unclear comments are worse than no comments. Aggressively purge
where not adding value. Update where incomplete/unclear/misleading/code changed underneath the comment. Add new
comments conservatively." And: "Make sure all function comments for auto-generated interface docs are as strong as
they can be".

So there are two jobs, and they pull in different directions:

1. **Comments inside the code** get fewer. Ask of each one: what would somebody do wrong without it? If nothing,
   it goes.
2. **Documentation of what others call** gets stronger. In Rust that is `///` and `//!` on everything public, which
   `cargo doc` shows. Somebody who writes a UI subsystem reads only that, and not the code.

Terry does not know Rust. So the documentation of a public function SHOULD make sense to somebody who has never
seen Rust.

## Where things stand

Counted on December 24, 2026, at commit `8a7c862`:

| Folder | Lines | Lines of documentation | Lines of other comments |
| --- | --- | --- | --- |
| `engine/src` | 9,000 | 1,141 | 77 |
| `engine/mediator/src` | 2,000 | 257 | 21 |
| `engine/tests` and `engine/mediator/tests` | 9,900 | 244 | 284 |
| `src/xpired` | 13,200 | 987 docstrings | 240 |
| `tests` | 8,400 | 278 docstrings | 213 |
| `viewer/src` | 3,800 | 176 | 26 |
| `viewer/tests` | 1,600 | 21 | 19 |

There are few comments inside the code already. Most of the work is in the documentation: 1,400 lines in Rust and
1,265 docstrings in Python.

## What we know is wrong or missing

1. **`cliff_height` in `src/xpired/rules.py`** says that an obstacle gives cover to "somebody in a ditch". The
   obstacle is in the ditch, and the person stands above it.
2. **`fall_damage` in the same file** says "for each `fall_height` of a fall, rounded down". Not the number of floors
   is rounded, but the damage: a fall of 4 costs 1. `engine/src/rules.rs` leaves the rounding out. It is right in
   [rules.md](rules.md).
3. **"Engine" stands alone** in about 40 comments, and in the `description` in `pyproject.toml`. AGENTS.md wants
   "sim engine" or "UI subsystem". `viewer/src/engine.ts` MAY keep its name in this card.
4. **361 public things in Rust have no documentation**, 254 of them fields. Most are in `events.rs` (118),
   `map_data.rs` (61) and `data.rs` (37). A name such as `max_turns` says enough, so this is a list to read and not
   one to fill. In `engine/mediator` it is 28, and those matter most, because a game calls that library. To see them:

   ```bash
   cd engine && touch src/lib.rs mediator/src/lib.rs && RUSTFLAGS="-W missing_docs" cargo check --workspace --target-dir target/docs-check
   ```

5. **The same rule is described up to three times:** in `rules.md`, in the docstring of `rules.py` and in `rules.rs`.
   `rules.md` decides. The other two SHOULD say what a number means, and leave the rule to `rules.md`.
6. **Other data about the code:** the descriptions in both `Cargo.toml` files, `pyproject.toml` and
   `viewer/package.json`, the help that the programs in `tests` print, and the reasons beside lint exemptions, about 55
   of them. [ADR0001](adr/0001-strict-sane-linting.md) has a new measure for turning off a rule.

## The rule that matters most

**#78 MUST NOT change what any program does.** No sim engine, no test and no name changes. If a name is the real
problem, write it on #79, which is about tech debt, and do not explain it in a comment.

Prove it, and do not only say it:

- For Python, parse each changed file before and after, leave out the docstrings, and compare the trees (`ast`).
- For Rust and TypeScript, leave out the comments and compare the rest. Nobody has written that program yet. It
  takes some care with `//` inside text, and `cargo fmt` may break lines in new places.
- `check.py` passes, and so does `uv run python tests/compare_fights.py --long`. It takes 9 minutes on 8 processors.

Two places where a comment is more than a comment:

- **Help texts.** Seven programs in `tests` and `xpired` itself print their docstring as `--help`. Changing that is
  fine, but look at the result.
- **`viewer/src/events.ts` is generated.** Change the Python files that its first line names, and run
  `uv run xpired types`.

## How to split the work

AGENTS.md allows up to 8 subagents, one level deep, at Opus/medium. With 8 processors and 32 GB, 4 or 5 at a time are
enough. Two agents MUST NOT change the same file.

| Part | Files |
| --- | --- |
| What a game calls | `engine/mediator`, `battle.rs`, `team_view.rs`, `choices.rs`, `events.rs`, `errors.rs`, `lib.rs` |
| Rules of a battle in Rust | The rest of `engine/src/battle`, `rules.rs`, `shots.rs`, `sight.rs`, `paths.rs`, `cover.rs`, `bots.rs` |
| Maps in Rust | `terrain.rs`, `to_map.rs`, `land.rs`, `data.rs`, `drawing.rs`, `map_data.rs` |
| The sim engine and server in Python | `src/xpired` without `places` |
| Places | `src/xpired/places`, `themes.py` |
| Tests and tools | `tests`, `engine/tests`, `engine/mediator/tests`, `check.py`, the descriptions of point 6 |
| Viewer | `viewer` |

Do the first part yourself, before the others start. It sets the tone, and it is the part that people outside this
repository will read.

Give every agent [rules.md](rules.md), and tell it to **check each comment against the code, and not only against its
sound**. A comment that reads well and is wrong is the worst kind. When a comment and the code disagree, one of the two
is a mistake. If it is the code, the agent stops and tells you, and you follow
[ADR0003](adr/0003-python-engine-as-witness.md#when-they-disagree) or make a card.

## Traps

- **The reason behind something odd.** A comment that says why the code is not simpler, what was tried, or what breaks
  otherwise MUST stay, unless it is no longer true. [speed.md](speed.md) is where failed attempts go.
- **Words that nobody can measure.** Terry removed "good", "clear" and "makes sense" from the ADRs, and wants to read
  what can be checked: a limit, a list, the name of a test.
- **Comments that name a card or a commit.** The code says what is true now, and the history has the rest.
- **One voice.** Several agents write in several voices. Read all of `cargo doc` once from start to end, before you
  say that it is done.
- **This repository is public**, and `cargo doc` may be the first thing that somebody sees of it.

## What is out of scope

- Changes to code, names and tests are #79.
- The documents in `docs`, apart from what is wrong because a comment was wrong. #76 cleaned them up.
- What a blocked door tells (#88), hostility between teams (#91) and everything else in Backlog.

## Done when

- Each point under "What we know is wrong or missing" is done, or the card says why not.
- Everything public in `engine/mediator` has documentation, or a name that says enough and is on a list on the card.
- `RUSTDOCFLAGS="-D warnings" cargo doc --no-deps --workspace` ends without a warning. It does today.
- The proof above shows that nothing but comments changed, and `check.py` and the long list pass.
- The card is in Ready For Review with a comment: how many lines went, stayed and came, which comments were wrong, what
  is now on #79, and what nobody read.
