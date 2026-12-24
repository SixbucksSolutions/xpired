# Handoff for #76: clean up the documents

**December 24, 2026**

> The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in [BCP 14](https://www.rfc-editor.org/bcp/bcp14) [[RFC2119](https://www.rfc-editor.org/info/rfc2119/)] [[RFC8174](https://www.rfc-editor.org/info/rfc8174/)] when, and only when, they appear in all capitals, as shown here.

This is for the architect who takes over #76. The card says what Terry wants, and its comments add what the
review (#75) found. Here is only what they do not say. Everything else is in [handoff.md](handoff.md). Delete
this file when #76 is done.

## Where things stand

- #76 is in Ready For Work, and no document has changed for it yet. Terry has not started it: the prompt that
  sends you here does.
- Terry's words: "Aggressively purge. Update what we do need. Add conservatively where gaps hurt."
- **Terry sees the plan first.** Show what you would delete, keep and rewrite, with a reason for each in a few
  words, and wait for the answer. Say what speaks against it too.
- The usual medium host is enough. This is mostly reading and writing, and one voice reads better than many,
  so subagents hardly help. One with fresh eyes could read the new README as somebody who has never seen
  Xpired.

## What is out of scope

- Comments in the code belong to #78, and tests to #77. The names in the code are done.
- Nothing about how the game behaves changes, so `FORMAT` and the fingerprints stay as they are.
- The rules in AGENTS.md are Terry's. Their wording may follow the new names. What a rule asks for, and whether
  it goes, is for Terry to say.

## What we know about each document

| Document | Words | What we know |
| --- | --- | --- |
| [README.md](../README.md) | 2,200 | Says "early in wave 1", although wave 2 plays whole battles. Says that the code of wave 1 is meant to be replaced, while ADR0003 keeps it for good. Does not mention the `SimMediator`. Has no picture. Half of it explains how to play. |
| [AGENTS.md](../AGENTS.md) | 1,400 | Has the rules about names, and breaks them itself, as in "Engine rules" and "wave 2 engine". |
| [ADR0001](adr/0001-strict-sane-linting.md) | 450 | Nothing wrong that we know of. |
| [ADR0002](adr/0002-sight-with-bit-masks.md) | 400 | Replaced by ADR0005. Describes nothing that still exists, and no code mentions it. |
| [ADR0003](adr/0003-python-engine-as-witness.md) | 370 | Still holds. Speaks of wave 2 as something to come, "probably in Rust". |
| [ADR0004](adr/0004-map-format.md) | 1,060 | Nothing wrong that we know of. |
| [ADR0005](adr/0005-sight-with-real-heights.md) | 1,850 | "The rules" goes for both sim engines and has to survive somewhere, because code points to it. "Decision" and the title describe only how Python does it. Rust follows each line directly. |
| [ADR0006](adr/0006-old-saves-keep-working.md) | 710 | Still holds. |
| [ADR0007](adr/0007-rust-for-the-wave-2-engine.md) | 2,940 | Mostly a report on a test, with times older than [speed.md](speed.md). What still matters are the rules under "Decision", the reasons for Rust and perhaps the table of crates. See below for two numbers. |
| [speed.md](speed.md) | 3,050 | AGENTS.md sends people here before they make anything faster. The first tables are older than ChaCha20, and the text says that they are a record. |
| [handoff.md](handoff.md) | 2,400 | Loses every part that is done or has moved. |
| [Mara's notes](<L7-L8 Review/L7 - 2026-12-23.md>) | 1,060 | Hers. The next Mara starts with them, so they stay as they are. |
| [Posters](posters) | | Seven pages. Page 6 says that a save has format 15, and it is 16 since ChaCha20. |

- **Two numbers in ADR0007.** It says that each place on a map takes 24 bytes. `TerrainGrid` has five tables
  now, and the last look at it gave 40. Its count of 236 mistakes may be wrong, as a comment on #79 explains.
  If the text around them goes, nobody has to count again.
- **Names.** "Engine" stands without "sim" about 110 times: 30 in ADR0007, 18 in speed.md, 14 in README.md, 13
  in ADR0003, 11 in handoff.md, 10 in AGENTS.md. README.md has "game engine", "rules engine" and "graphics
  engine" in one table. Search across line breaks, because "sim" may be at the end of the line before. Delete
  first and rename after that, or you rename what is about to go.

## The pictures

- `docs/posters/posters.py` has what they should show: page 1 has what is inside a battle, page 2 who creates
  one and what happens on every order, and page 7 who is who. Three small pictures work better than one.
- **Two comments on the card are out of date.** The shape they call a target has been built since #83, so no
  picture has to say that it shows something to come. Only the Adapters are missing (#74), and the bug report
  (#82). The shape with `Constants` was dropped before that. `FORMAT` in Rust is in AGENTS.md by now, too.
- The posters are for paper: 14 by 8.5 inches, without color. A picture in README.md has other needs, such as
  a narrow window and the dark mode of GitHub. GitHub draws Mermaid from text, which is easy to change and
  leaves little control over how it looks. Ask Terry which way to go.

## What needs a home

- "What #84 decided" in [handoff.md](handoff.md) holds rules that have to last, about the seed and ChaCha20.
  An ADR of its own is one way.
- "Who decided what" and "Known gaps" there are the only record of some decisions. Look at each before it goes.
- The names of the big parts, the layout of a save and why the shape is as it is live only in comments on #79
  and on the posters. Those comments replace each other several times, and the newest one counts.

## Traps

- Before an ADR goes or gets another number, search the code for it. Mentioned there are ADR0001 (`check.py`,
  `pyproject.toml`, `engine/Cargo.toml`), ADR0004 (`map_data.rs`), ADR0005 (`sight.rs`, `sight.py`,
  `slow_sight.py`, `test_sight.py`) and ADR0007 (`game_data.py`). The texts and the board mention them too.
- `check.py` does not notice a broken link between documents. Check them yourself, headings included.
- A document with rules says once that it uses the keywords of BCP 14, as this one does.
- This repository is public and part of a portfolio. Somebody who has never heard of Xpired reads README.md
  first.
- A new version of the posters needs a new PDF, as AGENTS.md says, and the old one goes.

## Done when

- Terry approved the plan, and every document says only what is true now.
- `check.py` passes, no link is broken, and "engine" stands alone only in names and quotes.
- The card is in Ready For Review with a comment: what went, what stayed, and where the parts that moved are now.
