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
help from Python.

The sim engine in Python MUST NOT have tests of its own. Only the comparison with Rust checks it: both get the same
battle and the same orders, and the event log from Python MUST be byte for byte the one from Rust. This is about the
sim engine only. What else Python does, such as the browser's games, the server and the drawings of places, keeps its
tests.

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
4. Write down the plan that makes both agree again, on a card with priority P0: what changes in which sim engine, which
   test in Rust would have noticed it, and what happens to saves. The plan MUST name the class of mistakes that this
   one belongs to, and what will stop the others.
5. Go on with other work only when both agree again and `check.py` passes.

To say what is wrong, ask [the written rules](../rules.md), and not the code. For one setup and the same orders, they
MUST allow exactly one result:

| The rules allow | Then |
| --- | --- |
| Exactly one result | A sim engine that gives another one is wrong and MUST be fixed. That can be both. |
| More than one result, or they say nothing | The mistake is in the rules. Somebody MUST decide, and write it down so that only one result is left, before any code changes. |
| Exactly one result, and it makes the game unbalanced | Terry changes the rule, and then both sim engines follow. |

Balance is measured and not felt: over many seeds, soldiers should win between half and two thirds of the battles that
`compare_battles.py` plays.

Where the rules are silent, Terry decides whatever a player could notice. The architect decides the rest, such as
which of two tiles with the same score a bot takes. Maps and bots are no exception.

For now, the architect MAY decide what a player could notice too. Terry is fine with any reasonable decision, as
long as it is written down and consistent (December 24, 2026).

From version 1.0 on, a fix is for new battles only. A battle that started before it keeps the rules it started
with, the mistake included ([ADR0006](0006-old-saves-keep-working.md)). So nobody has to fear deciding.

It MUST NOT matter which of the two is easier to change. Once people play with Rust, that will always be Python,
because no save depends on it.

### How they are compared

- The expected events MUST come from Rust, in the [saved battles](../../engine/tests/recordings) too.
  `write_saved_battles.py` writes those, and refuses when Python plays them in another way.
- Every run MUST play the same battles, from fixed seeds. Nobody can then call a failure bad luck, and anybody can
  repeat it. The seeds MUST be spread over the whole range from 0 to 2^256 - 1, with both ends, and MUST also have
  short ones among them, because we promise that any seed works.
- A generated battle in which the two ever disagreed MUST stay in the short list for good.
- Battles between bots are not enough, because bots seldom do what is rare. The comparison MUST also use random
  legal orders, orders that are not allowed, and maps made for rare things.
- It MUST count how often each thing on its list came up, and fail when one never did. That once showed that no
  door had ever been closed.
- A test SHOULD be able to say what the dice roll, and MUST then fail when some of those rolls are left over.

`compare_engines.py`, `compare_fights.py` and `compare_maps.py` in [`tests`](../../tests) do this. There are two
lists of battles:

| List | Battles | On 8 processors | When |
| --- | --- | --- | --- |
| `compare_fights.py --short` | About 4,800 | A minute | `check.py` runs it before every push. |
| `compare_fights.py --long` | About 48,000 | 9 minutes | It MUST pass before a change to a sim engine is merged. |

A run MUST NOT take longer than 15 minutes on 8 processors, because nobody waits for one that does.

A mistake that shows in 1 of 1,000 battles gets past the short list about once in 100 times. One that shows in 1 of
10,000 gets past it 6 times in 10, and past the long list once in 100 times. No number of battles finds what never
comes up in them, which is why the comparison counts it.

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
| Compare only saved recordings | They show only what somebody thought of, and every change to the rules makes them out of date. |
| Keep Python, but let it fall behind | A witness that disagrees for known reasons gets ignored. |

## When to reopen

Look at this again after 20 changes to the rules in a row in which the comparison found nothing that `cargo test`
had missed. The number is a reason to look, and does not decide anything.
