# Handoff

**December 24, 2026**

This is for the session that takes over as architect. It holds only what is not written down elsewhere. Read
[AGENTS.md](../AGENTS.md) first, and what it points to. The Xpired board has the work.

Delete what is done or has moved to a better place, and the whole file when nothing is left.

## Where things stand

- The sim engine in Rust makes every map, plays by every rule and has the bots. The `SimMediator` runs the
  turns, saves, loads and writes logs. The browser game still runs on Python.
- **Next is tech debt (#79),** and then planning (#80). They wait in Ready For Work, and nothing starts until Terry says so.
- **How #79 goes:** Terry, a second opinion at L7, whom the card calls Anne, and the architect each read the code first. Then they
  meet, and **the architect goes first**: which parts to work on, and a rough plan for each. So read the whole code before that, and
  not only the comments on the card. Those have a long list from #75, #78 and #102. The meeting ends with a set of cards.
- **#78 and #102 wait for Terry's review.** They wrote all comments and all engineering documents again, for
  [an intern](../WRITING.md#the-intern). #102 has a list of 12 rules that are in [rules.md](rules.md) for the first time.
- **Cards in Backlog that came out of that:** three small mistakes (#94, #95, #96), questions about rules and numbers (#97 to #100),
  odd spots in the code (#101), and a package for standard algorithms (#103). Terry said on December 24 that nobody needs to start
  one of them now.
- Terry's favorite for the planning is moving the browser game to Rust (#74).
- [How Xpired is built](architecture.md#how-it-is-tested) says what the tests are for. The programs that make
  mistakes on purpose, in hundreds of copies, are on #77.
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
- Mara is a second opinion at Opus/xhigh, in a session of its own that Terry asks for. A new one starts with
  [her last notes](<L7-L8 Review/L7 - 2026-12-23.md>), and ends by writing new ones there with the day in the
  name. Ask her without giving your own answer first, and settle a disagreement with her before you write
  anything down.
- For the review, Terry treated the sim engine in Python as frozen: it changes only for a mistake that we can
  reproduce. The first new rule ends that, because ADR0003 wants it in both. That is for #80.

## A new host

1. Run `uv run check.py`. It takes about a minute and a half with 8 processors.
2. Run `uv run python tests/check_fingerprints.py --python`. If a result is not the right one, stop and find out
   why, because replays, saves and the second sim engine depend on it. When random numbers change,
   [ADR0008](adr/0008-secret-seeds-and-chacha20.md) says which results have to agree. The keeper makes those
   for amd64.

One agent at a time needs no more than 4 processors and 16 GB of memory. The keeper does everything about the
lease, and `ListAgents` shows its name. Measurements run on the host. For one on Terry's laptop, an architect MUST
ask Terry first, and the architect of any other project that is using it.

## Decisions about what is not built yet

- Natural bridges and arches wait for version 2.
- Doors will swing through real space in the 3D graphics too.
- A key drops when whoever carries it dies (#59, which has a complete design on the card).
- The cone of flying glass reaches one tile farther than the explosion (#61). The code is on the branch
  `p2/shards`, was not reviewed, and is far behind `main`. Take over its tests and its idea for the cone, and
  expect to write the rest again.

## Known gaps

[The rules](rules.md#where-both-sim-engines-are-wrong) have those about the rules.

- The Python server tells the name of an alien that nobody has seen, if somebody orders a shot at it by hand
  (#86).
- Load times in Python are close to the limit on the largest maps made for testing. The slowest one that we know
  takes about 0.4 seconds on Terry's laptop.
- Woods in the outback never get the name "among the gum trees", because that takes two of them and the theme
  allows one.
- Bots know how to use stairs but seldom do: 7 times in 600 battles.
