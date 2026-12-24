# Handoff

**December 23, 2026**

> The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in [BCP 14](https://www.rfc-editor.org/bcp/bcp14) [[RFC2119](https://www.rfc-editor.org/info/rfc2119/)] [[RFC8174](https://www.rfc-editor.org/info/rfc8174/)] when, and only when, they appear in all capitals, as shown here.

This is for the session that takes over as architect. It holds only what is not written down
elsewhere. Read these first: [AGENTS.md](../AGENTS.md), the [README](../README.md), and the
[decisions](adr), above all 0003 to 0007.

Delete this file when what it says is done or has moved to a better place.

## Where things stand

The sim engine in Rust makes every map, plays by every rule and has the bots, and `check.py` compares
all of it with the one in Python. Since #83 it has the shape that Terry, Mara and the architect agreed on
in the review (#75), which the [posters](posters) show. Next to it is the package `engine/mediator` with
the `SimMediator`: she runs the turns, saves, loads and writes the logs. `battles`, a small program in
there, lets anybody try it.

The browser game still runs on Python. It moves to Rust with #74, which needs only an Adapter now. New
saves of the `SimMediator` have format 15. The recordings of Python and the browser are in format 14, and
new battles start with version 3 of the rules. The only other branch is `p2/shards`, described under
Paused.

## What comes next

**Pick up here: #84, hiding the seed of a battle and making it impossible to guess. It is In Progress,
and nothing is built yet.** Terry has approved #83. After #84 come documents (#76), tests (#77), comments (#78), tech
debt (#79) and planning (#80), in the triage order. Nothing else starts until Terry says so. Moving the
browser game to Rust (#74) is Terry's favorite for the planning.

### What we know about #84

Terry has decided: first tell no team the seed, then replace SplitMix64 with ChaCha20 and a much larger
seed. The card has the reasons, the numbers and a try-out in Python that matches RFC 8439 and OpenSSL.
Merge the two parts one after the other, because only the second one changes battles.

**Part 1, tell nobody the seed:**

- **Both sim engines in one commit.** Terry wants it in Python too. It is the kind of mistake for which
  Python may change: it was reproduced, and what Python does is wrong.
- **The first event of a team.** `_as_known_to` in `src/xpired/battle.py` and `as_known_to` in
  `engine/src/battle/senses.rs` leave out the units of the others already, but not the seed. There is a
  pattern for this: `EnemySighted` takes the place of `UnitSpotted` in what a team learns, and a recording
  never holds it. An event of its own for the start would keep `BattleStarted` as it is. A seed that can be
  empty is the other way, and it reaches into every place that reads a setup.
- **No format changes in this part.** All events, recordings, saves and `replay_checksum` keep the seed. If a save from
  before does not load any more, something went too far.
- **`games.py`** lists the seed of every save. That is fine once the battle is over.
- **The viewer** makes the random seed itself (`main.ts`), shows it above the map (`session.ts`), and sends it
  back to start the same battle again. So the server has to choose the seed when nobody typed one, and has
  to start a battle again without telling it. Whoever types a seed knows it, and that is fine. After the
  battle, the seed may be shown.
- **The `SimMediator`** gives out `TeamUpdate`, `Opened`, `ListedSave` and `Problem`. None of them may hold the
  seed. The save and the log on the disk do, and that is fine for now.
- After changing events or `games.py`, run `uv run xpired types`. `viewer/src/session.ts` is two lines short
  of the longest file that the linter allows.
- **Tests:** in both languages, put everything that a team is sent into one text and look for the seed in it.
  Take a seed that cannot be there by accident, such as 3141592653. `tests/compare_fights.py` compares what
  each team learns, so it notices when only one of the two changed.
- Look at it in a browser at the end: a new battle, a typed seed, the same battle again, the list of saves,
  and a battle that is over.

**Part 2, ChaCha20:**

- One generator for both languages, with the published numbers as a test in each. The nonce says what the
  numbers are for. Now, the map and the battle differ only by an XOR with a constant: `OTHER_RANDOM` in
  `engine/src/terrain.rs`, and a bare number near the end of `src/xpired/terrain.py`.
- The architect suggests that the seed becomes any text, with its SHA2-256 as the key. Tell Terry before
  you build it, because it changes what a person types and sees.
- Every battle changes. So `FORMAT` goes up in all places that AGENTS.md names, in the `SimMediator` too.
  `viewer/tests/battle.jsonl`, the fingerprint below and every test that rests on one seed have to be made
  again. Look at each of those tests: it was written for something that this seed showed, and the new
  battle may not show it.
- Run `tests/compare_battles.py` before and after, because bots play other battles then. The numbers under
  "How work gets done" still have to come out.
- Measure the speed of both, and the half second for loading.
- **Before Ready For Review, the keeper tests it on Terry's laptop.** Terry wants to be sure that Linux on
  arm64 and Windows on amd64 give the same bits. Push the branch, and ask the keeper with the commit to run
  `uv run check.py` and `uv run python tests/compare_battles.py save FILE` there. The fingerprint of the 600
  battles has to be the same as on this host, and so do the checksums of a few saves of `battles` with the
  same seeds. A checksum of a whole file differs, because it has an ID and a time in it: compare the lines
  of the setup, the orders and the `replay_checksum`.

### Open since #83

- `battles`, the program to try out the `SimMediator`, calls its build `0.1.0` in the log. A real game has to
  say exactly which build it is.
- Nobody has tried the `SimMediator` on Windows yet.

### What we know about #76

Terry asks to purge aggressively, to update what we need, and to add only where a gap hurts. Show Terry
what you would delete, keep and rewrite before you change anything. Comments in the code belong to #78,
and the names in the code are done.

- **Names.** The section "Names" in AGENTS.md is new, and most texts are older. "Engine" stands without
  "sim" about 120 times in the documents. README.md has "game engine", "rules engine" and "graphics
  engine" in one section.
- **README.md** says "early in wave 1", although wave 2 plays whole battles. It says that the code of
  wave 1 is meant to be replaced, while ADR0003 keeps it for good. It has no picture.
- **The diagram.** `docs/posters/posters.py` has what it should show: who creates a battle, what is
  inside it, and what happens on every order.
- **ADR0002** is replaced by ADR0005 and describes nothing that still exists.
- **ADR0005** has two halves. "The rules" goes for both sim engines, and comments in the code point to
  it, so it has to survive somewhere. "Decision" describes only how Python does it, and so does the
  title. Rust follows each line directly.
- **ADR0007** is the longest one with about 2,700 words, and most of it is a report on a test. Its times
  are older than [speed.md](speed.md). It says that each place on a map takes 24 bytes, but `Grid` has
  five tables with 8 bytes for each place now, which makes 40. Its count of 236 mistakes may be wrong,
  as a comment on #79 explains. What still matters are the rules under "Decision", the reasons for Rust
  and perhaps the table of crates.
- **This file** loses every part that is done or has moved.
- Before an ADR goes or gets another number, search the code for it: ADR0001, 0004, 0005 and 0007 are
  mentioned there.

### Working with Terry and Mara

- A question from Terry is a real question and not a hint. Terry wants opinions, and also what speaks
  against them.
- A name has to make sense to an intern on the first day. Terry checks every name that way.
- Mara is a second opinion at Opus/xhigh, in a session of its own that Terry asks for. A new one starts
  with [her last notes](<L7-L8 Review/L7 - 2026-12-23.md>), which also have open questions about the
  design, and ends by writing new ones there with the day in the name. Ask her without giving your own
  answer first, and settle a disagreement with her before you write anything down.
- For the review, Terry treated the Python sim engine as frozen: it changes only for a mistake that we
  can reproduce. The first new rule breaks that, because ADR0003 wants it in both. That is for #80.

## First steps in a new place

1. Run `uv run check.py`.
2. Run `uv run python tests/compare_battles.py save before.txt`. The fingerprint of these 600
   battles is `7bfa33d6473ce266` at commit `d536c3d`. Windows with an x64 processor and Linux with
   an arm64 one gave the same, and every other computer MUST as well. If one does not, stop and find
   out why, because replays, saves and the second engine all depend on it.

`play.ps1` is for Windows. The README says how to play on other systems. The limit of half a second
for loading is meant for a player's computer, so a result from a busy or a much faster one says
little. The slowest test battle takes about 0.41 seconds to load on Terry's laptop, with the Python
engine.

`check.py` takes about 2 minutes on a host with 4 processors, and 1.6 with 8. Terry offers a larger
host if work needs one. For one agent at a time, 4 processors and 16 GB of memory are enough: in the
3.5 hours of work on speed, something waited for a processor during 15 minutes, and memory never ran
short. Several agents who build and test at the same time are the reason to ask for 8. To find out,
read `/proc/pressure/cpu` and `/proc/pressure/memory` before and after the work. Cards that need a
larger host have a tag, which [AGENTS.md](../AGENTS.md) explains. The keeper does everything about the
lease, and `ListAgents` shows its name.

Measurements run on the host. For one on Terry's laptop, an architect MUST ask first: Terry, and the
architect of any other project that is using it. Then the keeper runs it, and whoever made room hears
as soon as it ends.

## How work gets done

The architect plans, reviews and merges, and other agents build. Terry asked for it this way.

1. Give each card its own worktree and branch, and an agent at Opus/medium. AGENTS.md has the
   limits. Two agents SHOULD NOT change the same part of the engine at the same time.
2. Give the agent the card, what the card leaves open, the files that matter, and the rules below.
3. When it reports, read every changed line yourself. A report says what an agent believes, and
   the code says what is true.
4. Merge `main` into the branch, run `uv run check.py` there, and look at the change in a browser
   when it can be seen. Try something the agent did not try.
5. Merge into `main` with `--no-ff`, check the language of the changes, and push.
6. Move the card to Ready For Review, and write on it what the next reader needs to know. Only
   Terry moves a card to Completed.

To see whether a test notices mistakes, make some on purpose in a copy. Each one MUST still compile
and MUST change what the code does, and an unchanged copy has to pass. One test here once turned a
rule into a syntax error, and passed because an engine that stops also gives a different answer.

A change to the rules or to bots also needs `tests/compare_battles.py`, before and after. No battle
may end without a winner, and soldiers should win between half and two thirds of them. A change
that is only about speed or structure MUST NOT change a single battle.

A change that is meant to make something faster SHOULD be measured before and after, on the same
computer with nothing else running: `uv run python tests/compare_speed.py --save before.json`, then
the same with `after.json`. `--compare before.json after.json` prints the difference. It takes about
2 minutes. `--seeds 600 --processes 4` measures more battles.

### What every agent is told

- Stay in your worktree. Commit in small steps to your own branch, and do not push, merge or
  rebase unless you are asked to.
- Do not use `git stash`. All worktrees share one list of stashes, so one agent can get the changes of
  another. Commit unfinished work to your branch instead.
- Write a test for every rule, and see it fail before the rule exists. Do not weaken a test to make
  it pass. If a rule changed on purpose, say which tests had to change and why.
- Prefer the simplest code that does the job, and delete what your change makes unnecessary.
- A change to the map format or to the events is as small as it can be, and the report explains it.
- Do not start other agents, touch the board, or stop programs that you did not start.
- Report what you built, what you decided where the card was silent, what could clash with other
  work, what you measured, and what does not work. Say it plainly.

### Clean room

The code, the maps and the words are our own. Terry cares about this a great deal.

- An agent that reads the code or the tests of another game MUST NOT write ours. It describes a
  situation in plain words, and an agent that has seen only that description writes the test.
- Maps come from photos and descriptions of real places, and real bases are never copied. Images
  from map services MUST NOT be traced.

## Who decided what

What the cards and decisions already say is not repeated here.

**Terry decided:**

- Shots and beams never destroy walls. Grenades and rockets do.
- Vehicles can be destroyed, and that is part of the fun.
- The walls below windows are bulletproof.
- Tiles do not know about structures. Structures know their tiles.
- Natural bridges and arches wait for version 2.
- Whether to build something or use what exists gets asked again for every part in Rust.
- Say "versioned set of rules", and not "rule numbers".
- A grenade explodes on the tile where it is aimed, and its damage is certain. It does not bounce,
  roll or wait.
- Nobody aims a grenade at a tile that no one on their side sees right now.
- Doors swing through real space, in the engine and later in the graphics too.

**The architect decided, and Terry may change it:**

- A doomed building warns both sides, and falls at the end of the other side's next turn.
- Outer doors open into the building. A door that is known to be blocked is not offered, and one
  that turns out to be blocked costs the action.
- A key drops when whoever carries it dies.
- The cone of flying glass reaches one tile farther than the explosion.
- A soldier who dies in the blast that opens a wall still tells the squad what is behind it.
- Somebody who spots an enemy on the way keeps walking.
- An explosion breaks what it can before it hurts anybody, so a wall that it destroys protects
  nobody. A high wall or a floor that still stands protects people, but not the things behind it.
- A grenade flies up to 24 high, which is `throw_height` in the rules and about as high as a real
  one. It gets over most houses with one floor, and only over narrow ones with two.

## Known gaps

- When an enemy fires from out of sight, bots remember the tile. A person is told the tile too, but
  the viewer shows no marker there. How much a person should learn from a shot is for Terry to say.
- An explosion protects people behind a wall, but it still damages the obstacles there.
- Load times are within the limit on every generated map we measured, but not by much: at most about
  0.37 seconds for the longest battle on 30 of them. A map made only for testing, seed 150 with
  hills everywhere and two more floors on every roof, takes about 0.7 seconds. The limit covers
  every battle that the rules allow, so the Python engine breaks it there. The tests use seed 1.
- `viewer/src/session.ts` is two lines short of the most that the linter allows. The next change
  there has to move something out first.
- Both engines share a small mistake. When a wall that has no ground on either side is destroyed,
  its edge still blocks sight as if ground were there. `tests/slow_sight.py` has it right. None of
  1,500 generated maps has such a wall, so it matters only once places have holes in the ground.
- Woods in the outback never get the name "among the gum trees", because that takes two of them and
  the theme allows one.
- Bots know how to use stairs but seldom do. In 600 battles they climbed or went down 7 times.

## Paused

- **Flying glass (#61)** is built, on branch `p2/shards`. It was not reviewed, and `main` has moved
  a lot since: tiles are in one table, rules are in a set, and explosions have changed. Take over
  its tests and its idea for the cone, and expect to write the rest again on top of `main`. Its
  recording format is number 10, which is taken, so it needs a new one.
- **Locks and keys (#59)** have a complete design on the card and no code.
