# ADR0003 · Keep the Python sim engine as a witness

**Accepted · 2026-12-22**

> The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in [BCP 14](https://www.rfc-editor.org/bcp/bcp14) [[RFC2119](https://www.rfc-editor.org/info/rfc2119/)] [[RFC8174](https://www.rfc-editor.org/info/rfc8174/)] when, and only when, they appear in all capitals, as shown here.

## Question

The sim engine in Rust ([ADR0007](0007-rust-for-the-wave-2-engine.md)) does everything that the first one, in
Python, does. What happens to the one in Python?

## Decision

It stays, and it checks the one in Rust. Both play the same battles, and every battle has to come out the same.

- Given the same setup and orders, both sim engines MUST produce the same events, in the same order and with
  the same numbers.
- A change to the rules MUST reach both in the same commit.
- `check.py` MUST compare the two, and MUST fail when they disagree.
- A difference MUST be fixed or explained before a push. Neither is right by default:
  [the written rules](../rules.md) decide, and the wrong one is fixed.
- The sim engine in Rust MAY add things that do not change an event, such as other ways to store or search the
  map.

How they are compared:

- Battles between bots are not enough, because bots seldom do what is rare. The comparison MUST also use random
  legal orders, orders that are not allowed, and maps made for rare things.
- It MUST count what came up, and fail when something that matters did not. That once showed that no door had
  ever been closed.
- A test SHOULD be able to say what the dice roll, and MUST then fail when some of those rolls are left over.
- When the two disagree, the orders and both results SHOULD be saved as a small file that can become a test.

`compare_engines.py`, `compare_fights.py` and `compare_maps.py` in [`tests`](../../tests) do this.

## Why

Two programs written separately rarely make the same mistake. A bug in one of them shows up as a battle that
ends differently, along with the first event that went wrong. The first one they found was in Python: a line of
sight could slip through the ground where two slopes meet.

This works because a battle has one seed, uses only whole numbers and records everything that happens. Python
also stays the quickest place to try out a new rule.

The price is that every rule is written twice.

| Option | Why not |
| --- | --- |
| Drop the Python sim engine | Nothing independent would check the other one. |
| Compare only saved recordings | They go out of date with every change to the rules, and somebody has to make new ones with the sim engine under test. |
| Keep Python, but let it fall behind | A witness that disagrees for known reasons gets ignored. |

## When to reopen

Look at this again if writing rules twice slows the project down more than the bugs it catches would.
