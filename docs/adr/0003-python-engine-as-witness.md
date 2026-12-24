# ADR0003 · Keep the Python sim engine as a witness

**Accepted · 2026-12-22**

> The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in [BCP 14](https://www.rfc-editor.org/bcp/bcp14) [[RFC2119](https://www.rfc-editor.org/info/rfc2119/)] [[RFC8174](https://www.rfc-editor.org/info/rfc8174/)] when, and only when, they appear in all capitals, as shown here.

## Question

The sim engine in Rust ([ADR0007](0007-rust-for-the-wave-2-engine.md)) does everything that the first one, in
Python, does. What happens to the one in Python?

## Decision

It stays, and it checks the one in Rust. Both play the same battles, and every battle has to come out the same.

Terry, December 24, 2026: "Rust is authoritative and what we will ship to customers. Python is an excellent
witness." So written tests of the rules MUST be in Rust, where `cargo test` has to notice a broken rule without
help from Python. The comparison keeps Python right, so Python needs no written tests of the same rules.

- Given the same setup and orders, both sim engines MUST produce the same events, in the same order and with
  the same numbers.
- A change to the rules MUST reach both in the same commit.
- `check.py` MUST compare the two, and MUST fail when they disagree.
- A difference MUST be fixed before a push. An explanation is not enough.
- The sim engine in Rust MAY add things that do not change an event, such as other ways to store or search the
  map.

### When they disagree

**Everything else stops.** Nobody wins by default, not even Rust, although it is the one that we ship. A
disagreement is proof that something is wrong, and both sim engines are suspects until somebody knows what. A default
would hide it.

This is about every disagreement that nobody expected. While somebody writes a new rule on a branch, and only one
sim engine has it so far, the two differ on purpose.

1. Stop. No other change to the sim engines goes into `main` until this is over. Whoever finds it MUST tell the
   architect at once, and the architect tells Terry.
2. Save the smallest case that shows it, with the orders and both results. It becomes a test.
3. Find the root cause: what is wrong, since when, which battles and saves it touches, and why no test noticed it
   earlier. A fix MUST NOT go into `main` before that is known.
4. Write down the plan that leads back to good, on a card with priority P0: what changes in which sim engine, which
   test in Rust would have noticed it, and what happens to saves.
5. Go on with other work only when both agree again and `check.py` passes.

To say what is wrong, ask [the written rules](../rules.md), and not the code:

| The rules | Then |
| --- | --- |
| Are clear | Whichever sim engine is wrong MUST be fixed. That can be both. |
| Say nothing, or can be read in two ways | The mistake is in the rules. Somebody MUST decide and write it down before any code changes. |
| Are clear, but make a bad game | Terry changes the rule, and then both sim engines follow. |

Where the rules are silent, Terry decides whatever a player could notice. The architect decides the rest, such as
which of two equally good tiles a bot takes. Maps and bots are no exception.

For now, the architect MAY decide what a player could notice too. Terry is fine with any reasonable decision, as
long as it is written down and consistent (December 24, 2026).

From version 1.0 on, a fix is for new battles only. A battle that started before it keeps the rules it started
with, the mistake included ([ADR0006](0006-old-saves-keep-working.md)). So nobody has to fear deciding.

It MUST NOT matter which of the two is easier to change. Once people play with Rust, that will always be Python,
because no save depends on it.

### How they are compared

- Battles between bots are not enough, because bots seldom do what is rare. The comparison MUST also use random
  legal orders, orders that are not allowed, and maps made for rare things.
- It MUST count what came up, and fail when something that matters did not. That once showed that no door had
  ever been closed.
- A test SHOULD be able to say what the dice roll, and MUST then fail when some of those rolls are left over.

`compare_engines.py`, `compare_fights.py` and `compare_maps.py` in [`tests`](../../tests) do this.

## Why

Two programs written separately rarely make the same mistake. A bug in one of them shows up as a battle that
ends differently, along with the first event that went wrong. The first one they found was in Python: a line of
sight could slip through the ground where two slopes meet.

This works because a battle has one seed, uses only whole numbers and records everything that happens. Python
also stays the quickest place to try out a new rule.

That both agree is no proof that they are right. [One mistake about sight](../rules.md#where-both-sim-engines-are-wrong)
is in both, and only a third program, `tests/slow_sight.py`, shows it.

The price is that every rule is written twice, and that a hole in the rules can hold up a push until somebody
decides.

| Option | Why not |
| --- | --- |
| Drop the Python sim engine | Nothing independent would check the other one. |
| Compare only saved recordings | They go out of date with every change to the rules, and somebody has to make new ones with the sim engine under test. |
| Keep Python, but let it fall behind | A witness that disagrees for known reasons gets ignored. |

## When to reopen

Look at this again if writing rules twice slows the project down more than the bugs it catches would.
