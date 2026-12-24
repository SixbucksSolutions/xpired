# How to write for Xpired

> The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in [BCP 14](https://www.rfc-editor.org/bcp/bcp14) [[RFC2119](https://www.rfc-editor.org/info/rfc2119/)] [[RFC8174](https://www.rfc-editor.org/info/rfc8174/)] when, and only when, they appear in all capitals, as shown here.

This is about comments, documentation and everything else that we write about the code. It is for people and for AI
agents.

## Who reads it

There are three kinds of readers. Before you write, decide which one it is for. A document that is for everybody helps
nobody.

| Reader | Reads | Wants |
| --- | --- | --- |
| **A player** | The [README](README.md) and [playing.md](docs/playing.md) | To know in half a minute what this is and how to start it. Knows nothing about code. |
| **Our intern,** a college student after the second year, on the first day here | Comments, docstrings, documentation of what is not public, and everything else in [`docs`](docs) | To understand why the code is as it is |
| **Somebody who builds on it** in a fork or a game of their own | [forking.md](docs/forking.md), and what `cargo doc` shows of [`engine/mediator`](engine/mediator) and of what a game gets from the sim engine | To change something and see it work. Does not know us, and may never have seen Rust. |

## The README

It is for players, and it is short. Whoever opens it decides in seconds whether to stay.

- The top MUST say what Xpired is, show a picture of it, and lead straight to starting the game.
- It MUST NOT explain the code, the tests or how we work. One link leads to [forking.md](docs/forking.md), and
  everything for developers starts there.
- Whatever a player does not need before the first battle SHOULD be in [playing.md](docs/playing.md).

## People who build on it

Xpired is under the MIT License because we want others to build on it. So they get real help:
[forking.md](docs/forking.md) MUST have every step from a fresh copy to a change that works. Whoever changes something
that a step there relies on, such as a command, a file or the check that fails on purpose, MUST try that step again.

They do not know our names, our board or our habits. So a page for them says what a thing does before it says what we
call it.

## The intern

Some codebases are friendly to somebody new, and some are hostile. We want to be the first kind. Whoever has 20 years
behind them and opens a file here for the first time is glad about the same comments, so writing for the intern helps
everybody.

The intern is smart, and has had two years of Rust and Python and a course in data structures.

| Knows, so do not explain it | Has not seen, so help |
| --- | --- |
| Loops, closures, iterators, `Option`, `Result`, traits, ownership | What the compiler does with the code: inlining, overflow checks, what a panic leaves behind |
| Vectors, hash maps, trees, heaps, stacks and queues, and what they cost | Algorithms, such as Dijkstra's for the cheapest way, or a flood fill |
| Classes, dataclasses, type hints, generators | Packing many yes-or-no answers into the bits of one number |
| JSON, tests, Git | Fractions done in whole numbers, random numbers that anybody can repeat, checksums |
| Turn-based games, from playing them | Our code: which parts there are, and why it is done in this way and not in the obvious one |

TypeScript was not in those two years. Most of it reads like what they know, and the rest needs a word.

## The test

Read the code without its comments, as the intern. Most logic is obvious, and gets no comment. Where you stop and think
**"What on earth is this?"**, write one. That is where the code looks more complicated than it has to be. Say **why it is
like this**. Where an algorithm or a data structure comes up that the intern has not seen, name it, and
[link to its description](#a-comment-is-not-a-description).

**If you are not sure why, ask Terry.** A reason that somebody guessed MUST NOT be written down as if it were known.
Look in the history, in [speed.md](docs/speed.md) and in the [decisions](docs/adr) first. Put what is left on the
board.

A comment that helps does one or more of these:

- **It gives the thing its name.** "This is Dijkstra's algorithm" can be looked up. A link to our own description follows.
- **It says why.** Why not the simpler way that the intern would have taken, what breaks without this line, what was
  tried.
- **It says what the pieces stand for.** What a bit, a pair of numbers or a unit of time means here.
- **It shows a small example** with real numbers, in a line or two.
- **It points to where the rest is:** the rule in [rules.md](docs/rules.md), the measurement in
  [speed.md](docs/speed.md), the decision in [an ADR](docs/adr), the big picture in
  [architecture.md](docs/architecture.md). The ADRs also say what we did not choose, and why.

A pointer names the file, and the heading as an anchor: `docs/rules.md#movement`. It MUST NOT name a line, in a
document or in code, because the next edit moves the line and nobody notices. For code, name the file and the function.
[`test_links.py`](tests/test_links.py) fails when a pointer in the code leads nowhere.

No test notices when a section is still there, and no longer says what a comment promises. So whoever changes what a
section says SHOULD search for its anchor, and check that everything pointing there still gets what it came for. Fixing
a typo does not need that.

```bash
git grep "rules.md#movement"
```

## A comment is not a description

How a standard algorithm or a clever data structure works MUST be described in a document, and exactly once:
`docs/algorithms.md`, unless an ADR has it already. The code has its name and a link to that heading, with the anchor. So nobody has to read 80 lines of text before the code begins, and a correction
is made in one place.

- **In the document,** start from zero. Whoever wrote the clever part understands it, and forgets what it takes to get there.
  Bits that stand for a map are hard for people with 20 years of experience too. Go there in small steps, with an example,
  and link to a good page elsewhere. Wikipedia is fine.
- **Beside the code** stays what is only about this place: why it is used here, what the pieces stand for, and which of several equal
  choices counts. That is a few lines.
- **What is our own stays in comments,** such as how a bot chooses or in which order land is laid out. That is no standard
  algorithm, and the comments in `bots.rs` and `terrain.rs` are the place for it.
- **Some old comments are still descriptions,** such as the top of [sight.py](src/xpired/sight.py). They move with a card of
  their own. You SHOULD NOT take them as an example.

## Engineering documents

Everything above goes for the documents in [`docs`](docs) too. They have a few traps of their own:

- **Say why before you say what.** A decision without its problem reads like an order. [ADR0008](docs/adr/0008-secret-seeds-and-chacha20.md)
  begins with how somebody could steal the seed, and then ChaCha20 makes sense.
- **Explain a word before you use it,** also our own, such as witness or slice. [The glossary](docs/glossary.md) has a heading for each,
  so a document or a comment can link to it where the word comes up first: `docs/glossary.md#witness`. Add a word when it means
  something special here, or when several documents need it. Leave out what anybody can look up.
- **Give an example with real numbers for every hard rule.** Let the code work the numbers out, and do not trust your head.
- **Say what to run,** where a document asks somebody to do something.
- **Let somebody read it who does not know the project,** and ask where they had to stop. You cannot see that yourself, because
  you know what it means. An AI agent with a fresh session can play that reader.

## Examples

**Nothing to explain.** The intern reads this loop faster than a sentence about it:

```rust
for unit in units {
    unit.start_turn(actions);
}
```

**A clever data structure.** Its name, the link, and what nobody can guess at this place:

```python
# The number of rows in a slice (docs/adr/0005-sight-with-real-heights.md#the-idea). It is more than
# the map has, because the south side of the last row is the north edge of the next one. It is a power
# of two, so that maps of a similar height share what `@cache` keeps.
self._rows = 1 << grid.height.bit_length()
```

**Something for the compiler.** Looking up `inline` tells the intern what it is, and leaves the real questions open: why
here, and why only here?

```rust
// `inline(always)` tells the compiler to copy this function into the ones that call it. That saves
// the call, and the compiler can simplify both together.
//
// Why here: this runs once for each tile of every line of sight, and almost all of the time of a
// replay goes there. Without it, a replay takes about 10% longer.
//
// Why only here: the compiler decides well by itself almost everywhere. On the other small
// functions of this loop, it brought nothing. docs/speed.md has the measurements.
#[inline(always)]
fn pass_floors(
```

## What a comment has to be

- **True.** Whoever writes or changes one MUST check it against the code. One that reads well and is wrong is worse
  than none. Whoever changes code MUST read the comments around it.
- **Needed.** It MUST NOT repeat what the name, the types or the next line say.
- **Something that can be checked.** A limit, an order, a number that somebody measured. Not "fast", "clean" or
  "makes sense".
- **About now.** It MUST NOT name a card, a commit or a day. The history has those.
- **No excuse for a bad name.** Change the name instead, or put it on the board. The three old names in
  [AGENTS.md](AGENTS.md#names) have cards already.

These MUST be written down, because nobody can see them in the code:

- Which of several equal choices counts, and in which order the dice are rolled. The two sim engines have to agree
  on both ([ADR0003](docs/adr/0003-python-engine-as-witness.md)).
- The unit of a number, when the name does not say it: tiles, percent, the scale of heights, milliseconds.
- Why a lint rule is turned off, beside the place where it is ([ADR0001](docs/adr/0001-strict-sane-linting.md)).

A rule of the game is written once, in [rules.md](docs/rules.md). A comment says what a number means and points there.

## Public documentation

In Rust, `///` and `//!` on what is public become pages. Everything public in `engine/mediator` MUST have documentation,
because whoever builds a game reads only that. It says what comes back, in which order, what is left out, and what can
go wrong. It explains Rust where Rust gets in the way. To read the pages as others do:

```bash
cargo doc --no-deps --workspace --open --manifest-path engine/Cargo.toml
```

A code block in there is a test, and `cargo test` runs it.

## Our language

- Short sentences and plain words, for people whose first language is not English. American spelling.
- A sentence, an item of a list and a line that a program prints start with a capital.
- The words in [the glossary](docs/glossary.md) are fixed, and those for the parts are under "Names" in
  [AGENTS.md](AGENTS.md#names). "Engine" never stands alone, and the `SimMediator` is "she".
- MUST, MUST NOT and SHOULD in capitals are for real rules only. A document that uses them says so at its top.
- This repository is public, so there is no swearing in it.
