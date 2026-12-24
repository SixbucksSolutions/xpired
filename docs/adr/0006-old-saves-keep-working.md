# ADR0006 · Old saves keep working from version 1.0 on

**Accepted · 2026-12-22**

> The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in [BCP 14](https://www.rfc-editor.org/bcp/bcp14) [[RFC2119](https://www.rfc-editor.org/info/rfc2119/)] [[RFC8174](https://www.rfc-editor.org/info/rfc8174/)] when, and only when, they appear in all capitals, as shown here.

## Question

A saved battle holds its start and every order, and loading it plays the orders again. If the
rules have changed since, the same orders lead to a different battle. What happens to
somebody's saves when the game is updated?

## Decision

They keep working, from version 1.0 on.

- A new version MUST open every battle saved by version 1.0 or later, and the battle MUST
  continue under the rules it started with. A new battle gets the newest rules.
- A battle MUST save the whole versioned set of rules it started with, and keep it until the end.
  Changing the rules then changes new battles only.
- The version is a name for people. It MUST go up when anything about the balance of a new battle
  changes, weapons, cover and ladders included. A rule or a bot MUST NOT read it, and loading a
  battle MUST NOT use it to look anything up.
- When the logic of a rule changes, the sim engine of the last release MUST be kept, and the game
  MUST use it for the battles that started with it.
- A fix for a mistake in a rule is a change to its logic too. It MUST NOT change a battle that started
  before the fix: that battle keeps the mistake until its end, and only new battles get the fix.
- `check.py` MUST replay a saved battle from every version since 1.0.

Before version 1.0 nothing is promised, even for versions that other people can already play.
Any change MAY make old saves unreadable, as long as their format goes up. There are two numbers for
that, both called `FORMAT`: one for the recordings of Python and the browser, and one for the saves of the
`SimMediator`. [AGENTS.md](../../AGENTS.md) says where they are. A small set of saved battles has
everything on the list in [`saved_battles.rs`](../../engine/tests/rules/saved_battles.rs), and makes `check.py` fail
when a rule for any of it changes and a `FORMAT` does not.

Keeping an old sim engine and replaying saves of old versions do not exist yet. Both have to be ready
before the first change to a rule after version 1.0 (#56 on the board).

[`rules.py`](../../src/xpired/rules.py) describes the set of rules, which is part of the setup of a
battle. What belongs to one weapon, grenade, unit, obstacle, link or kind of ground is
saved there instead. A battle with a number outside its limits, such as a turn without actions, MUST NOT
be opened. The limits are in `rules.py` and [`checks.py`](../../src/xpired/checks.py), and both sim engines have
to refuse the same battles. What only a bot uses to choose an order is not a rule and is not saved.

## Why

Starting a battle is a promise that you can come back to it whenever you like. An update must
not break it.

That goes for fixes as well. Somebody planned with what the game did and not with what we meant. If a
soldier lived through turn 5 because of our mistake, a fix that kills them the next time the save is
opened does not help anybody.

The promise starts at version 1.0 because the game has to be free to change direction while it
is being built. Carrying every experiment along would slow down all the work after it.

Most changes to the balance only change a value in the set of rules, and those cost nothing once
the set is in the save. A change to the logic costs more: each one after version 1.0 can mean one more old sim
engine to ship. Such an engine draws nothing and opens no files, so it is small. But the `SimMediator` then has
to talk to several versions of it, and nobody has worked out how. Bots can change at any time, because a
save holds the orders they gave and not how they chose them.

| Option | Why not |
| --- | --- |
| Refuse old saves | The players would lose their battles. |
| Let a fix reach old battles too | The orders after it would lead to another battle, or would not be allowed any more. |
| Save the state of the battle and continue under the new rules | The history could not be played again, and the numbers somebody planned with would change in the middle of a battle. |
| Keep every version of a rule in one sim engine | Both sim engines would fill up with old rules, and every new rule would have to work with all of them. |

## When to reopen

Look at this again before a release that would have more than 5 old sim engines in it. The number is a reason to
look, and does not decide anything.
