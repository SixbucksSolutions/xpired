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
- Numbers that the rules use SHOULD be saved with the battle, as those of weapons, cover and
  ladders already are. Changing one then changes new battles only.
- When the logic of a rule changes, the engine of the last release MUST be kept, and the game
  MUST use it for the battles that started with it. A rule SHOULD NOT ask which version it is.
- `./check.ps1` MUST replay a saved battle from every version since 1.0.

Before version 1.0 nothing is promised, even for versions that other people can already play.
Any change MAY make old saves unreadable, as long as `FORMAT` goes up.

## Why

Starting a battle is a promise that you can come back to it whenever you like. An update must
not break it.

The promise starts at version 1.0 because the game has to be free to change direction while it
is being built. Carrying every experiment along would slow down all the work after it.

Most changes to the balance are changes to numbers, and those cost nothing once they are in
the save. Keeping an old engine is cheap too. It draws nothing and only exchanges messages
with the viewer, so an old version is one more file to ship. Bots can change at any time,
because a save holds the orders they gave and not how they chose them.

| Option | Why not |
| --- | --- |
| Refuse old saves | The players would lose their battles. |
| Save the state of the battle and continue under the new rules | The history could not be played again, and the numbers somebody planned with would change in the middle of a battle. |
| Keep every version of a rule in one engine | Both engines would fill up with old rules, and every new rule would have to work with all of them. |

## When to reopen

Look at this again if the kept engines take up more room or work than the saves are worth.
