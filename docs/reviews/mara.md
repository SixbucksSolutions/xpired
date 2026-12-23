# Mara's review notes

**December 23, 2026**

Mara is the outside reviewer of Xpired: an L7 engineer who reads the code, has her own opinions and
changes nothing. These notes are from one Mara to the next, who starts with this file and remembers
nothing. They are notes and not rules.

What we agreed on is not repeated here. It is on #79, and the newest comment on each point counts.
[The posters](../posters) show the same in pictures, the names are in [AGENTS.md](../../AGENTS.md), and
#75, #76, #77 and #82 have the rest.

## Start here

1. Read "Names" in AGENTS.md. Most texts and all of the code are older than those names.
2. Find out how much of #79 is built. At commit `848ca79`, none of it was. The posters show the target,
   while the code still says `Field`, `Side`, `Dice` and `BattleStarted`.
3. Read the code before the documents, in this order: `battle.rs`, `battle/actions.rs`,
   `battle/losses.rs`, `battle/senses.rs`, `battle/knowledge.rs`, `events.rs`, `grid.rs`. That is most
   of what a battle does, in about 2,400 lines.
4. Go through the open questions below. Nobody has answered them yet.

The text of the posters is in `docs/posters/posters.py`, which is easier to search than the PDF.

## Open questions

We did not get to these, or I noticed them too late. The first two matter most.

1. **What crosses the line between `SimMediator` and `SimEngine`?** After version 1.0, an old save is
   opened by an old sim engine ([ADR0006](../adr/0006-old-saves-keep-working.md)). One `SimMediator` then
   talks to several versions of it, so orders, events and `TeamView` have to stay readable across all of
   them. Today, the public functions hand out references to live Rust objects, which cannot do that and
   cannot cross into C++ either.
2. **What happens when the sim engine panics?** A sum that does not fit stops it on purpose, also in a
   release build. Inside Unreal Engine 5, that could end the whole game. If somebody catches the panic
   instead, the `Battle` may be half changed and is no longer safe to use. Loading the last save again
   looks like the way out, but nobody has decided that.
3. **How many old sim engines will we ship?** Since a fix to a rule does not reach older battles, every
   such fix after 1.0 means one more. That is the right promise to players. Its price grows with every
   release, so count them.
4. **Does `Debug` give secrets away?** The compiler stops a bot that reads the ammunition of an enemy.
   But `Enemy` and `View` derive `Debug`, which prints private fields too, so a bot could format an
   enemy as text and find it there. No bot does. The same goes for `caused_by` once it is in the
   `TerrainGrid`.
5. **Does `SimMediator` do too much?** She runs the turns, saves, loads, writes logs, makes IDs, picks a
   sim engine and decides which events a UI may see. That is fine for a start. If she gets hard to test,
   saves and logs are the first thing to take out.

## Traps when #79 gets built

These are easy to miss, because ordinary battles look right.

- **Order by unit ID.** With one list for each team, somebody will go through the soldiers and then the
  aliens. In a normal battle that is the right order by luck: soldiers are 1 to 4, aliens 5 to 9. Only
  the rough battles of `tests/compare_fights.py` mix the IDs. It matters for who a grenade hurts and who
  a falling building hurts.
- **The turn limit.** "Is it over" can only be computed if the turn number moves on to 21. The event
  `battle_ended` still has to say 20, or the two sim engines disagree.
- **Three choices that look too complicated.** A unit does not know its team, a falling building names
  the team it waits for, and nothing asks for "the other side". Together they leave room for more than
  two teams, and for units that change teams. Simplifying one of them closes that door.

## What I have not read

- The map generator: only the start of `terrain.rs`, and just the names of the functions in `to_map.rs`,
  `land.rs` and `drawing.rs`
- Most of the tests, in both languages. I know what they cover from their names and from `check.py`.
- The browser viewer, except to see which fields of a save it uses
- How well `sight.rs` follows [ADR0005](../adr/0005-sight-with-real-heights.md). I read it and did not
  check it.

## Where I was wrong

- **One battle proves nothing.** I moved units around in one saved battle and said that every move gets
  noticed. In 40 battles, 21 of 720 did not. Try many seeds before saying "always" or "never".
- **I sent a number before I had counted.** It was off by one. Count first.
- **"Always" did not last an hour.** I said that a team always has at least one unit. Then we talked
  about units that change teams.
- **I asked what happens when we change the rules, and not what happens when somebody edits the save.**
  For every file, ask both.
- **I dropped data without asking who needed it.** The event logs could go, but the version of the events
  that each team gets went with them. It took until the last poster to notice.

## What worked

- **Two tests for stored data.** For a save: can the setup and the orders give it to us? For the state:
  can the rest of the state give it to us? The first keeps saves small, and the second keeps two copies
  from disagreeing.
- **The intern on day one.** Read each name as somebody who has never seen the code. That got rid of
  `Dice`, `Knowledge`, `View` and a few names of my own.
- **Answering before seeing the architect's answer.** Where we agreed, it meant something. Where we did
  not, the code decided, and either of us could change sides.
- **Terry's questions are real questions** and not hints. A short answer with a clear opinion helps most,
  along with what speaks against it.
- **Small experiments outside the repository.** A few lines of Rust showed which module can read a
  private field. A Python script that loads `viewer/tests/battle.jsonl`, changes one number and calls
  `replay` answers most questions about saves in seconds. `.venv/bin/python -B` leaves no files behind.
