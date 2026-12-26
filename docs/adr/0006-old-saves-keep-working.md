# ADR0006 · Old saves keep working from version 1.0 on

**Accepted · 2026-12-22**

> The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in [BCP 14](https://www.rfc-editor.org/bcp/bcp14) [[RFC2119](https://www.rfc-editor.org/info/rfc2119/)] [[RFC8174](https://www.rfc-editor.org/info/rfc8174/)] when, and only when, they appear in all capitals, as shown here.

## Question

A save does not hold how a battle stands. It holds the start and every order, and
[loading plays them all again](../architecture.md#what-a-save-holds). So when we change a rule, the same orders can lead
to another battle. What happens to somebody's saves when the game is updated?

## Why this matters

Starting a battle is a promise that you can come back to it whenever you like. An update must not break it.

**That goes for fixes as well,** which sounds wrong at first. Say that a soldier lived through turn 5 only because of a
mistake in our code. The player has gone on since then, and has given that soldier orders in turns 6 and 7. Now we correct
the mistake. If the fix reached the old battle too, the soldier would be dead in turn 5 the next time the save is opened,
and the orders after it would make no sense. Somebody planned with what the game did, and not with what we meant.

The promise starts at version 1.0 of the game, because until then we have to be free to change direction. Carrying every
experiment along would slow down all the work after it.

**From then on, it has no end.** Whoever opens a save from version 1.0 many years later can still go on with it. So we never throw
away what an old battle needs.

## Two kinds of changes

Everything here rests on this difference:

- **A number of the rules.** One is how many actions a unit has. Another is that overwatch leaves 70 percent of the chance to hit, so
  that 50 becomes 35. All of these are together in one set of rules, [`rules.py`](../../src/xpired/rules.py). A battle saves the
  whole set, like this: `"rules":{"version":3,"actions_per_turn":2,"close_range":5, ...}`. So an old battle simply goes on
  with its own numbers, and a change costs nothing.
- **The logic of a rule,** which is the code that uses the numbers. An example is that cover counts only on the sides that
  face the shooter. No number in a save can bring back the old code.

## Decision

Old saves keep working, from version 1.0 on. In this list, "version" means a version of the game, unless it says something
else.

- A new version MUST open every battle saved by version 1.0 or later, however old it is.
- **A battle locks its version of the sim engine and its rules when it begins.** It MUST continue with both until its end. A new
  battle gets the newest ones.
- **When a number changes:** a battle MUST save the whole set of rules it started with, and keep it until the end. Then the
  change reaches new battles only. What belongs to one weapon, grenade, unit, obstacle, ladder or kind of ground is not in
  that set. It is saved with the weapon, the unit and so on, and the same goes for it.
- **When the logic of a rule changes,** that makes a new version of the sim engine. Each version MUST ship as a library of its
  own, and the game MUST use it for the battles that started with it. We MUST NOT delete any of them. So after the first such
  change, the game comes with two sim engines, and after the second one with three.
- **When we correct a mistake in a rule,** that is a change to its logic too. It MUST NOT change a battle that started
  before the fix: that battle keeps the mistake until its end, and only new battles get the fix. Only Terry MAY allow an
  exception, one case at a time.
- **When we change how bots choose,** nothing has to be kept. A save has the orders that a bot gave, and loading carries out those.
  Nobody asks the bot again. So how it chooses is no rule, and it can change at any time.
- `check.py` MUST replay a saved battle from every version since 1.0.

**Two of these do not exist yet:** keeping an old sim engine, and replaying saves of old versions. How the `SimMediator` talks to
several sim engines is still open, and nobody has built it. One part of that is `FORMAT`, which is below. Today, a save with
another `FORMAT` is refused. After version 1.0, it must not be. It will probably say which sim engine to use, or how to read an
older layout, but nobody has decided that. All of this has to be ready before the logic of a rule changes for the first time after
version 1.0 (#0056).

**Before version 1.0, nothing is promised,** even for versions that other people can already play. Any change MAY make old
saves unreadable, as long as their `FORMAT` goes up, which the next part explains.

### Three numbers that go up

This is how it is today, before version 1.0:

| Number | It goes up when | What it is for |
| --- | --- | --- |
| `version` in the set of rules | Anything about the balance of a new battle changes: a number of the rules, but also a weapon, cover or a ladder | A name for people, so that they can say "that was under version 3". A rule or a bot MUST NOT read it, and loading a battle MUST NOT use it to look anything up. The numbers themselves are in the save, so nothing needs the name. |
| `FORMAT` of the recordings, which Python and the browser use | Old recordings can no longer be read, or no longer replay the same | A program that finds another number than its own says so and does not open the file. |
| `FORMAT` of the saves of the `SimMediator` | The layout of a save, an event or the logic of a rule changes, a fix included | The same. The player is told that the save comes from an older or a newer version of the game. |

> **Note, December 26, 2026:** The web page is gone. The recordings are there for the comparison of the two sim engines, and no player has one.

[AGENTS.md](../../AGENTS.md) says in which files the two `FORMAT`s are, and what to run after a change.

It is easy to forget one. So there are small [saved battles](../../engine/tests/recordings) in which everything rare
happens: a building falls on somebody, a door swings toward its user, both teams lose their last unit at once.
[`saved_battles.rs`](../../engine/tests/rules/saved_battles.rs) has the whole list. `check.py` plays them again, and fails
when one of them goes another way although no `FORMAT` went up.

### What cannot be opened at all

A battle with a number outside its limits MUST NOT be opened, for example one whose rules give units 0 actions in each turn.
The limits are in `rules.py` and [`checks.py`](../../src/xpired/checks.py), and both sim engines have to refuse the same
battles.

## What it costs

Most changes to the balance only change a number, and cost nothing. After version 1.0, a release with a change to the logic
means one more old sim engine to ship with the game, for good. It draws nothing and opens no files, so it is small.

| Option | Why not |
| --- | --- |
| Refuse old saves | The players would lose their battles. |
| Let a fix reach old battles too | The orders after it would lead to another battle, or would not be allowed any more, as with the soldier above. |
| Save how the battle stands, and continue under the new rules | Nobody could go back to an earlier turn or watch the battle again. And the numbers that somebody planned with would change in the middle of a battle. |
| Keep every version of a rule in one sim engine, with an `if` for each | Both sim engines would fill up with old rules, and every new rule would have to work together with all of them. |

## When to reopen

The number of old sim engines is no reason to do so. We first wanted to look at this again before a release with more than 5 of
them. On December 24, 2026, Terry decided that old saves work forever, however many sim engines that takes.
