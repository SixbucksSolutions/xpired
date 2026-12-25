# Handoff

**December 24, 2026**

This is for the session that takes over as architect. It holds only what is not written down elsewhere. Read
[AGENTS.md](../AGENTS.md) first, and what it points to. The Xpired board has the work.

Delete what is done or has moved to a better place, and the whole file when nothing is left.

## Where things stand

- **Next: Sprint Planning (#80), on the morning of December 25, 2026,** with Terry, Mara and the architect. It is the only card in Ready For
  Work, and its comments have the input for the meeting. Wake Mara's session if it still exists. Otherwise ask Terry for a new one at
  Opus/xhigh, which begins with [her last notes](<L7-L8 Review/L7 - 2026-12-24 - results of the tech debt paydown.md>).
- The sim engine in Rust makes every map, plays by every rule and has the bots. The `SimMediator` runs the
  turns, saves, loads and writes logs. The browser game still runs on Python.
- **The tech debt sprint (#79) is done,** and Terry has accepted all of its cards. Sprint Planning (#80) is next. Nothing is planned for the
  next sprint before that meeting, and #80 has Mara's ideas for it.
- **A hunt went through 348 tests and rare battles, and 72 of them were weak.** The lists on #138, #151, #152 and #153 say for each
  test which mistake makes it fail.
- **#78 and #102 are done,** and Terry approved both on December 24. All comments and all engineering documents are written for
  [an intern](../WRITING.md#the-intern) now. [rules.md](rules.md) got 12 rules that were only in the code before, and #102 lists them.
- **Cards in Backlog that came out of that:** two small mistakes (#94, #95), questions about rules and numbers (#97 to #100),
  odd spots in the code (#101), and a package for standard algorithms (#103). Terry said on December 24 that nobody needs to start
  one of them now.
- **Unreal Engine 5 takes the place of the web page as soon as possible** (#134, #136). The page gets no new features. #74 is much smaller
  now.
- **The first try with Unreal worked (#150).** A script in Python, attached to that card, plays a recorded battle with boxes in the editor
  on Terry's laptop. It MUST NOT become the real thing: it gets the whole recording, with the seed and every alien, and Python in Unreal
  works only in the editor. Mara and the architect would both try next whether Unreal can use the `SimMediator`: click a tile, and
  somebody walks. Terry decides that in Sprint Planning.
- [How Xpired is built](architecture.md#how-it-is-tested) says what the tests are for. The programs that make
  mistakes on purpose, in hundreds of copies, are on #77. So are the briefs for the agents of the last sprint, which worked well, and
  programs that compare two versions of the sim engine battle by battle.
- #74 needs an Adapter, and probably a little more: the browser asks for all events once a battle is over, and
  the `SimMediator` has no function that gives them.
- `battles`, the program to try out the `SimMediator`, calls its build `0.1.0` in the log. A real game has to say
  exactly which build it is.

## Working with Terry and Mara

- A question from Terry is a real question and not a hint. Terry wants opinions, and also what speaks against
  them.
- A name has to make sense to an intern on the first day. Terry checks every name that way.
- **When you do not know why something is as it is, ask.** Terry would much rather hear "nobody knows" than read a guess.
- **Say when a request turns out differently than expected.** Terry first asked to purge comments, and there are more of them now. The
  last comments on #78 say so, and why.
- Terry often writes from a phone, in a few words, while you work. File the card or answer first, and then go on.
- Terry allowed up to 16 agents at a time and two levels deep for #78, with 8 processors. [AGENTS.md](../AGENTS.md) says 8 and one level, so
  ask again.
- Mara is our team's L7 principal, and gives a second opinion. She runs at Opus/xhigh, in a session of her own that Terry asks for. A new one starts with
  [her last notes](<L7-L8 Review/L7 - 2026-12-24 - results of the tech debt paydown.md>), and ends by writing new ones there with the day in the
  name. Ask her without giving your own answer first, and settle a disagreement with her before you write
  anything down.
- **In a meeting, take one topic at a time:** a few sentences, what speaks against it, and one question. Long lists are too much. Terry cannot
  talk to Mara and the architect in one place, so the architect passes on every message word for word, in both directions.
- **Look for a decision on the board before you ask Terry something.** It may be on a card in Completed. We asked once about something that Terry had
  decided a few hours before.
- The sim engine in Python changes only when its job as a witness requires it. ADR0003 has the three reasons.

## A new host

1. Run `uv run check.py`. It takes about a minute and a half with 8 processors.
2. Run `uv run python tests/check_fingerprints.py --python`. If a result is not the right one, stop and find out
   why, because replays, saves and the second sim engine depend on it. When random numbers change,
   [ADR0008](adr/0008-secret-seeds-and-chacha20.md) says which results have to agree. The keeper makes those
   for amd64.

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
- A key drops when whoever carries it dies (#59, which has a complete design on the card).
- The cone of flying glass reaches one tile farther than the explosion (#61). The code is on the branch
  `p2/shards`, was not reviewed, and is far behind `main`. Take over its tests and its idea for the cone, and
  expect to write the rest again.

## Known gaps

[The rules](rules.md#where-both-sim-engines-are-wrong) have those about the rules.

- A battle that is over and could not be saved cannot be saved later (#155).
- Load times in Python are close to the limit on the largest maps made for testing. The slowest one that we know
  takes about 0.4 seconds on Terry's laptop.
- Woods in the outback never get the name "among the gum trees", because that takes two of them and the theme
  allows one.
- Bots know how to use stairs but seldom do: 7 times in 600 battles.
