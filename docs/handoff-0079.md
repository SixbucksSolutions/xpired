# Handoff for #79: find our tech debt, and pay some of it

**December 24, 2026**

> The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in [BCP 14](https://www.rfc-editor.org/bcp/bcp14) [[RFC2119](https://www.rfc-editor.org/info/rfc2119/)] [[RFC8174](https://www.rfc-editor.org/info/rfc8174/)] when, and only when, they appear in all capitals, as shown here.

This is for the architect who takes #79. The card says what Terry wants. Here is only what it does not say. Everything else is in
[AGENTS.md](../AGENTS.md) and [handoff.md](handoff.md). Delete this file when #79 is done.

## Where this stands

**The meeting is over,** and Terry approved all 28 topics on December 24, 2026. **Nothing is being built yet: Terry gives the word.**

- #79 is the epic, "Tech Debt Paydown Sprint". Eight stories block it, and that list is closed: #145, #149, #138, #131, #135, #96, #137 and #141.
  A weak test that #138 finds gets corrected there. Anything else goes to Backlog, unless Terry calls it a P0.
- **Begin with #145.** Until it is merged, `check.py` fails on Rust 1.101.0, and nothing can be pushed. The card has a first draft.
- Then #149, so that every agent works under the new rules. Then #138. Merge #131 before #135, because both change `open_battle.rs`. #96 goes with #135.
- A story has landed when it is merged, all checks pass, and Terry has moved it to Completed. Sprint Planning (#80) waits for all eight, and for the
  first answer about Unreal (#150), which needs Terry's desktop.
- If a story drags on, above all #138, Terry wants to hear it early.

**For the next meeting of this kind:** one topic at a time, a few sentences, what speaks against it, one question. Long lists were too much. Terry cannot
talk to Mara and the architect in one place, so the architect passes on every message word for word, in both directions. Only the architect writes on the
board, and the board lets a card get to Ready For Review only from In Progress.

## What Terry wants

**A focused sprint for tech debt and nothing else.** It has two halves:

1. **Find it.** Terry, Mara and you each read the code, separately. Then all three meet. **You go first:** the parts that you would
   work on, with a rough plan for each. Then Terry and Mara add what you have not named. The result is a small set of cards.
2. **Pay it.** You work through those cards.

**You MUST NOT change any code until Terry has given the word.**

Mara is our L7 principal. She has a session of her own, which Terry starts. You SHOULD NOT send her your list before the meeting. If
both of you find the same thing without talking, that says more.

## The code

A good order for reading is the way of an order through the code. [architecture.md](architecture.md#what-happens-on-every-order) has a
table with the functions.

| Part | Lines, without tests | Look at |
| --- | --- | --- |
| A battle, in `engine/src/battle.rs` and `engine/src/battle` | 3,300 | Can one say in a sentence what each file is for? `terrain_grid.rs` is the longest file we have. |
| Sight, paths, shots, cover, explosions, bots | 1,900 | What is hard because the problem is hard, and what because of how it is written? |
| The maps: `terrain.rs`, `land.rs`, `to_map.rs`, `drawing.rs` | 2,300 | In her first review, Mara had not got to most of these. |
| `engine/mediator/src` | 1,800 | Does she do too much? This is what #74 will build on. |
| Python, in `src/xpired` | 6,900 | What is only there for the browser game, and goes away with #74? |
| The page, in `viewer/src` | 4,200 | Mara had not got to this one either. |
| Tests in Rust and Python | 19,000 | Would each one notice a mistake? |

Agents can read in parallel. But you have to know the code yourself at the meeting, so use them for a second look and not for the first one.

## Traps

- **Not a single battle may change** when you change structure or speed. After every step: `check.py`. Before a merge: the long list,
  `uv run python tests/compare_fights.py --long`.
- **A new name can change a save.** What serde writes into JSON comes from the names in the code. Then `FORMAT` has to go up
  ([ADR0006](adr/0006-old-saves-keep-working.md#three-numbers-that-go-up)).
- **Pointers in comments break when you rename a file or a heading.** `tests/test_links.py` tells you. When you change what a section says, look at who
  points to it, as [WRITING.md](../WRITING.md) asks.
- **Look at how things rest on each other.** [speed.md](speed.md#how-to-read-the-next-two-lists) has ideas that rest on some code. Whoever rewrites that code has to
  look at the idea again.
- **The program that proves "only comments changed"** is attached to #78. For renames, the comparison of whole battles does the same job.

## Many agents on one host

With 32 processors, several agents can build at the same time. When there are four or more of them, give each its own processors, and the brief says
which. Everything that the agent starts then stays on those:

```bash
taskset -c 0-7 uv run check.py
```

With fewer agents, leave it alone, because Linux shares well by itself. Each agent needs its own worktree in any case. Nothing else may run while
somebody measures speed.

## Done when

- The meeting has taken place, and there is a card for each part that Terry chose, in the order in which to do them.
- Those cards are done, reviewed and merged, and no battle has changed that should not.
- The comments on #79 that nobody took up have a card or a reason why not.
- #79 is in Ready For Review. Its last comment says what we paid, what we left, and why.
- This file is gone, and [handoff.md](handoff.md) says what comes next.
