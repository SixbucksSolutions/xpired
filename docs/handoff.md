# Handoff

**December 28, 2026**

> The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in [BCP 14](https://www.rfc-editor.org/bcp/bcp14) [[RFC2119](https://www.rfc-editor.org/info/rfc2119/)] [[RFC8174](https://www.rfc-editor.org/info/rfc8174/)] when, and only when, they appear in all capitals, as shown here.

This is for the session that takes over as architect. It holds only what is not written down elsewhere. Read
[AGENTS.md](../AGENTS.md) first, and what it points to. The Xpired board has the work.

Delete what is done or has moved to a better place, and the whole file when nothing is left.

## Where things stand

- **Sprint01 (#0158) is done.** Terry played it on December 28, 2026, lost a whole battle in Unreal, won the same one at the second try, and passed the demo (#0181). All of its cards are in Completed.
- **Now come the rest of the ceremonies,** which #0174 keeps track of. [What is next](#what-is-next) has the order. They hold up the planning of Sprint02 (#0175).
- **How the game is going to look is decided,** in [ADR0010](adr/0010-a-scale-model-in-real-light.md). Nothing of it is built. Terry wants better graphics before any change to the balance.
- The sim engine in Rust makes every map, plays by every rule and has the bots. The `SimMediator` runs the
  turns, saves, loads and writes logs.
- **The tech debt sprint (#0079) is done,** and Terry has accepted all of its cards.
- **A hunt went through 348 tests and rare battles, and 72 of them were weak.** The lists on #0138, #0151, #0152 and #0153 say for each
  test which mistake makes it fail.
- **#0078 and #0102 are done,** and Terry approved both on December 24. All comments and all engineering documents are written for
  [an intern](../WRITING.md#the-intern) now. [rules.md](rules.md) got 12 rules that were only in the code before, and #0102 lists them.
- **Backlog was groomed on December 25, 2026.** Four cards went, and about 15 were corrected.
- **The web page is gone** (#0136), and the game in Unreal is the only UI subsystem. What somebody misses gets built there.
- **The script from the first try with Unreal (#0150) MUST NOT become the real thing:** it gets the whole recording, with the seed and every alien, and Python in Unreal
  works only in the editor. The real game is in [`unreal`](../unreal). One can play a whole battle in it, with grenades, overwatch and buildings that come down.
- [How Xpired is built](architecture.md#how-it-is-tested) says what the tests are for. The programs that make
  mistakes on purpose, in hundreds of copies, are on #0077. So are the briefs for the agents of the last sprint, which worked well, and
  programs that compare two versions of the sim engine battle by battle.
- The `SimMediator` shows a battle of two bots to nobody, and cannot give all events once a battle is over. #0177 is for that.
- `battles`, the program to try out the `SimMediator`, calls its build `0.1.0` in the log. A real game has to say
  exactly which build it is.

## What is next

1. **#0205 and PSC024 (#0188), in one lease of the Windows host.** First four corrections and a few times, and then the speed of the game. The last comment on #0205 says how far each branch is. Ask Terry before you ask the
   keeper for the host, because Terry had it turned off to save money.
2. **PSC030, the meeting (#0173).** What the demo found is in the comments of #0181, with Terry's words. The large ones have cards: a building falls at once (#0203), and the same battle again (#0204). Small ones have none yet: aiming before a shot, Tab, a
   reason for a button that is gone, which weapon somebody has, and the 20 turns that nobody mentions. The notes of Mara and the architect are in [L7-L8 Review](<L7-L8 Review>).
3. **PSC040, the cleanup (#0171),** with the stories #0195 to #0201, and then the others by their numbers.
4. **The planning of Sprint02 (#0175).** Terry has set the direction, and #0206 has the proposal for the look.

## The Windows host

It is a g6.8xlarge with an L4, for about $3.49 an hour while it runs. It has been off since the evening of December 28, 2026. Its three disks are kept, for about $24 a month.

- **It has everything:** Unreal 5.9.0 on `D:`, our folders on `E:`, and the compilers and Epic's launcher on `C:`. The game that Terry played is in `E:\demo`. The keeper gets the same host again with `--gpu l4`.
- **Somebody has to start a session on it.** Terry or the keeper does that, at Opus/high. It gets a brief from the architect, and reads the last comments on #0205 first.
- **An agent there has the rights of an administrator, and Terry's PowerShell has not.** What the agent creates, Terry cannot delete. So an agent MUST NOT start the game in a folder in which Terry plays.
- **`E:\payback.py` begins the first battle of the demo again,** until #0204 is built. Both saves are on the branch `sprint01/demo-battles`.
- **Before agentspace 1.24, Unreal needs a backup (#0202),** because a lease that runs out deletes its disks from then on.
- Terry sees that desktop with `agentspace-operator desktop -Host xpired`, on the laptop.

## The game in Unreal

- **What Unreal draws comes from `scene` and `changes`,** and what a click means from `click`. When something is missing there, it gets changed in Rust, and nobody works around it in C++.
- **Nothing of Epic's gets into the repository.** Look at files that resemble Epic's templates before a push, because a push cannot be taken back. A built game goes nowhere (#0178).
- **When you review, try mistakes on purpose yourself,** and look at the pictures. That found two keys that no test had noticed.
- **Count for [ADR0003](adr/0003-python-engine-as-witness.md#when-to-reopen):** 3 cards in a row found nothing, #0139, #0094 and #0190.
- There is no session on the laptop any more. Terry's laptop can still build the game, and its graphics card is weak.

## The board

- A new card can be created only in Backlog and in Ready For Work. For another lane, create it there and move it.
- The priority of a card cannot be lower than that of a card that it holds up. To lower several, lower all of them in one call.
- Comments cannot be changed later. When one is wrong, post a correction.

## Working with Terry and Mara

- A question from Terry is a real question and not a hint. Terry wants opinions, and also what speaks against
  them.
- A name has to make sense to an intern on the first day. Terry checks every name that way.
- **When you do not know why something is as it is, ask.** Terry would much rather hear "nobody knows" than read a guess.
- **Say when a request turns out differently than expected.** Terry first asked to purge comments, and there are more of them now. The
  last comments on #0078 say so, and why.
- **Terry works on several projects at once.** So ask for one thing at a time, and say exactly where to click and what to type. Say it again when it comes up later.
- Terry often writes from a phone, in a few words, while you work. File the card or answer first, and then go on.
- **A message from Terry that arrives while you work can change the one before it.** Terry thinks aloud, so read all of them before you act.
- Mara is our team's L7 principal, and gives a second opinion. She runs at Opus/xhigh, in a session of her own that Terry asks for. A new one starts with
  the folder [L7-L8 Review](<L7-L8 Review>), and reads all of it, the newest file first, because it is her memory of the project. She ends by writing
  a new file there, with the day in its name. Ask her without giving your own answer first, and settle a disagreement with her before you write
  anything down.
- **In a meeting, take one topic at a time:** a few sentences, what speaks against it, and one question. Long lists are too much. Terry cannot
  talk to Mara and the architect in one place, so the architect passes on every message word for word, in both directions.
- **Look for a decision on the board before you ask Terry something.** It may be on a card in Completed. We asked once about something that Terry had
  decided a few hours before.
- **Count before you say how often something happens,** and do not pass on a gap from an old text without checking it. Both went wrong once.
- **What Terry says while playing goes onto the card at once,** word for word, without the swearing. Terry reports a lot in passing, and most of it is gone an hour later.
- The sim engine in Python changes only when its job as a witness requires it. ADR0003 has the three reasons.

## A new host

1. Run `uv run check.py`. It takes about a minute and a half with 8 processors.
2. Run `uv run python tests/check_fingerprints.py --python`. If a result is not the right one, stop and find out
   why, because replays, saves and the second sim engine depend on it. When random numbers change,
   [ADR0008](adr/0008-secret-seeds-and-chacha20.md) says which results have to agree. The keeper makes those
   for amd64.

**When the folder of the repository has moved, delete `.venv` and `engine/target` before the first check.** Both remember the old path. The tests that
compile C++ then fail with "No such file or directory", and nothing is wrong with the code.

One agent at a time needs no more than 4 processors and 16 GB of memory. The keeper does everything about the
lease, and `ListAgents` shows its name. Measurements run on the host. For one on Terry's laptop, an architect MUST
ask Terry first, and the architect of any other project that is using it.

**When four or more agents work on one host,** give each its own processors, and say which in the brief. Everything that the agent starts then stays on
those. Six are enough for one that builds and tests. Nothing else may run while somebody measures speed.

```bash
taskset -c 0-5 uv run check.py
```

Before you merge a change of structure or speed, run the long comparison too: `uv run python tests/compare_fights.py --long`. It takes about 2 minutes
with 32 processors.

At the end of the tech debt sprint, all checks passed on Linux, with Arm and with x86-64 processors, and on Windows with x86-64. The fingerprints were the
same everywhere. The last code of the sprint is `79cd660`.

## Decisions about what is not built yet

- Natural bridges and arches wait for version 2.
- Doors will swing through real space in the 3D graphics too.
- A key drops when whoever carries it dies (#0059, which has a complete design on the card).
- The cone of flying glass reaches one tile farther than the explosion (#0061). The code is on the branch
  `p2/shards`, was not reviewed, and is far behind `main`. Take over its tests and its idea for the cone, and
  expect to write the rest again.

## Known gaps

[The rules](rules.md#where-both-sim-engines-are-wrong) have those about the rules.

- A battle that is over and could not be saved cannot be saved later (#0155).
- Woods in the outback never get the name "among the gum trees", because that takes two of them and the theme
  allows one.
- Bots know how to use stairs but seldom do: 7 times in 600 battles.
