# ADR0003 · Keep the Python sim engine as a witness

**Accepted · 2026-12-22**

> The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in [BCP 14](https://www.rfc-editor.org/bcp/bcp14) [[RFC2119](https://www.rfc-editor.org/info/rfc2119/)] [[RFC8174](https://www.rfc-editor.org/info/rfc8174/)] when, and only when, they appear in all capitals, as shown here.

## Question

The sim engine is the part of Xpired that knows the rules. We wrote it in Python first, and then a second one in Rust
([ADR0007](0007-rust-for-the-wave-2-engine.md)), which does everything that the first one does and will be in the finished
game. What happens to the one in Python?

## Decision

**It stays, as a [witness](../glossary.md#witness).** In a trial, a witness tells what happened, independently of everybody else. Here, both sim
engines play the same battles, and every battle has to come out exactly the same. When it does not, something is wrong.

Terry, December 24, 2026: "Rust is authoritative and what we will ship to customers. Python is an excellent
witness." So Rust is the one that has to be right in the end. It does not mean that Rust is always right: when the two disagree, the
[written rules](../rules.md) decide.

**Rust gets everything first, and Python follows.** Terry, the same day: "Python is a fast follower to Rust." So nobody tries
out a new rule in Python because it is easier to change, and brings Rust along later. Python follows in the same commit. So
`main` never has a witness who disagrees.

**Python changes only when its job as a witness requires it.** These are the only reasons:

- [The rules](../rules.md) have changed.
- Something else that the comparison covers has changed in Rust. Today that includes the bots and the map generator.
- Python gives another result than it should.

You MUST NOT make it simpler or faster for its own sake. Comments, and what a linter or a new version of Python demands, do not
change what it does, and MAY change.

**When the web page is gone, Python checks only the rules of a battle,** and no longer the bots and the map generator. A change to
the rules can break a save. A change to those two cannot, because a save has the finished map and every order. Until then, the
page needs both of them in Python, and the comparison covers them.

> **Note, December 26, 2026:** The web page is gone, with its games and its server in Python. The bots and the map generator are still in Python, and
> the comparison covers them until somebody takes them out (#0132).

## Why

Two programs written separately rarely make the same mistake. So a mistake in one of them shows up as a battle that
ends differently, and we even see the first event that went wrong. The first one that we found this way was in Python: two
people could see each other through the ground, exactly where two slopes meet.

This works only because the same setup and the same orders always give the same battle.

**What it cannot do:** when both agree, that is no proof that they are right. Both can be wrong in the same way.
[The rules](../rules.md#where-both-sim-engines-are-wrong) list what we know of. For sight, which has the most complicated
rules, there is a third program for that reason, `tests/slow_sight.py`.

**The price** is that every rule is written twice. And when the written rules do not say what should happen in some case,
nobody can push until somebody has decided.

| Option | Why not |
| --- | --- |
| Drop the Python sim engine | Nothing independent would check the other one. |
| Save some battles once, and compare only with those | They show only what somebody thought of, and every change to the rules makes them out of date. |
| Keep Python, but let it fall behind | A witness that disagrees for known reasons gets ignored. |

## When you change a rule

1. Write it down in [rules.md](../rules.md) first. That document decides who is right.
2. Write a test for it in Rust, in [`engine/tests/rules`](../../engine/tests/rules), and see it fail.
3. Write the rule in Rust first, until that test passes. Then write it in Python. Both MUST be in the same commit.
4. Run all checks. They also compare the two sim engines, and MUST fail when those disagree:

   ```bash
   uv run check.py
   ```

5. Before the change is merged, run the long comparison. It takes 9 minutes on 8 processors, and MUST pass:

   ```bash
   uv run python tests/compare_fights.py --long
   ```

6. Report what the comparison found once both languages had the rule, and `cargo test` had missed. If that is nothing, report
   "nothing". This goes for a fix too. The architect writes it on the card, with the number of such cards in a row that found
   nothing, this one included. That number says [when to look at this decision again](#when-to-reopen).

[AGENTS.md](../../AGENTS.md) has more steps, for example which numbers have to go up.

**While you work on it, the two may disagree.** That is what you expect, as long as only one of them has your rule. A
difference that you did not expect is [something else](#when-they-disagree). Either way, it MUST be gone before a push. To explain it is not enough.

**Where the tests go:**

- Tests that somebody writes for one rule MUST be in Rust. `cargo test` has to notice a broken rule without help from
  Python, because Rust is what we ship.
- The sim engine in Python MUST NOT have tests of its own. They would check the same rules a second time, and somebody
  would have to change them with every rule. The comparison does more: the list of events from Python MUST be the one from
  Rust, byte for byte, with the same numbers in the same order. This is about the sim engine only. What else Python does,
  such as the browser's games, the server and the drawings of places, keeps its tests.

The sim engine in Rust MAY have things that Python does not, as long as they change no event, such as another way to store
or search the map.

## How they are compared

Three programs in [`tests`](../../tests) do it:

| Program | What it compares |
| --- | --- |
| `compare_maps.py` | The maps that both make from the same seed |
| `compare_engines.py` | Answers about one map: who sees whom, what a step costs, what cover there is |
| `compare_fights.py` | Whole battles, order by order |

- **Nothing is left to luck.** Every run MUST play the same battles, from the same seeds. So nobody can call a failure bad
  luck, and anybody can repeat it.
- **The seeds MUST be spread over the whole range,** from 0 to 2^256 - 1, with both ends. That is the
  [range we promise](0008-secret-seeds-and-chacha20.md#decision). There MUST also be small ones such as 7, which people
  type.
- **Battles between bots are not enough,** because bots seldom do what is rare. The comparison MUST also use random
  legal orders, orders that are not allowed, and maps made for rare things.
- **It MUST count what came up.** The comparison has a list of things that have to happen in it, such as "a door closes", and
  fails when one never did. That once showed that no door had ever been closed in any battle. So nobody had checked
  that rule at all, and everything had looked fine.
- **A battle in which the two ever disagreed MUST be played in every run from then on,** if it came from the map generator. For
  that, add its seed to `KEPT` in `compare_fights.py`.
- **What is expected MUST come from Rust,** in the [saved battles](../../engine/tests/recordings) too.
  `write_saved_battles.py` writes those, and stops without writing anything when Python plays them in another way.
- **A written test SHOULD be able to say what the dice roll.** It then gives a list, such as 50 for "it hits" and 3 for the damage,
  and MUST fail when a roll is left over at the end. If the 3 was never used, the rule forgot to roll for damage.

There are two lists of battles, a short one for every day and a long one:

| Command | Battles | On 8 processors | When |
| --- | --- | --- | --- |
| `compare_fights.py --short` | About 4,800 | A minute | `check.py` runs it before every push. |
| `compare_fights.py --long` | About 48,000 | 9 minutes | It MUST pass before a change to a sim engine is merged. |

A run MUST NOT take longer than 15 minutes on 8 processors, because nobody waits for one that does.

**How much do they find?** That depends on how rare a mistake is:

| The mistake shows in | The short list misses it | The long list misses it |
| --- | --- | --- |
| 1 of 1,000 battles | Once in 100 times | Practically never |
| 1 of 10,000 battles | 6 times in 10 | Once in 100 times |
| No battle in the list, because what it needs never comes up | Always | Always. That is why the comparison counts what came up. |

## When they disagree

This is about a disagreement that nobody expected.

**Everything else stops.** Nobody wins by default, not even Rust, although it is the one that we ship. A
disagreement is proof that something is wrong, and both sim engines are suspects until somebody knows what. If we always
believed Rust, we would hide the mistakes in Rust.

1. **Stop.** No other change to the sim engines goes into `main` until this is over. Whoever finds it MUST tell the
   architect at once, and the architect tells Terry. The architect is whoever plans the work and merges the changes, usually
   an AI agent. If you do not know who it is, ask Terry, who leads the project.
2. **Save the smallest case that shows it,** with the orders and both results. `compare_fights.py` does that for you: it
   leaves out orders, people and parts of the map for as long as the two still disagree, and saves what is left in
   `engine/target/disagreements`. Once it has the right answer in it, the file moves to
   [`engine/tests/saved`](../../engine/tests/saved), and is a test from then on. (That folder has questions with their answers. The
   whole battles that notice a changed rule are in `engine/tests/recordings`.)
3. **Find the root cause:** what is wrong, since when, which battles and saves it touches, and why no test noticed it
   earlier. A fix MUST NOT go into `main` before that is known.
4. **Write down the plan** that makes both agree again, on a card with priority P0, which is the highest: what changes in
   which sim engine, which test in Rust would have noticed it, and what happens to saves. The plan MUST also say what kind of
   mistake this is, and what will stop others of that kind. "This wall was rounded down" is one mistake. "Numbers below 0 are
   rounded differently in Python and Rust" is the kind.
5. **Go on with other work** only when both agree again and `check.py` passes.

**Who is wrong?** Ask [the written rules](../rules.md), and not the code. For one setup and the same orders, they
MUST allow exactly one result:

| The rules allow | Then |
| --- | --- |
| Exactly one result | A sim engine that gives another one is wrong and MUST be fixed. It can be that both are wrong. |
| More than one result, or they say nothing | The mistake is in the rules. Somebody MUST decide, and write it down so that only one result is left, before any code changes. |
| Exactly one result, and it makes the game unfair to play | Terry changes the rule, and then both sim engines follow. |

It MUST NOT matter which of the two is easier to change. Python will be the easier one as soon as people play with Rust. A save is
played again by the sim engine in Rust, so a change there can break somebody's battle, and a change in Python cannot. That is no
reason to say that Python is wrong.

## Who decides when the rules say nothing

- **Today,** the architect MAY decide everything. Terry is fine with any reasonable decision, as
  long as it is written down and consistent (December 24, 2026).
- **Later,** Terry decides whatever a player could notice, also about maps and bots. The architect decides the rest, such as which
  of two equally good tiles a bot takes.
- Nobody has to be afraid of deciding wrong. From version 1.0 on, a change is for new battles only, and a battle that has
  started keeps the rules it started with, the mistake included
  ([ADR0006](0006-old-saves-keep-working.md)). So we can always correct it later.
- Whether the game is fair is measured and not felt. The soldiers, whom the player commands, should win between half and
  two thirds of the battles that bots play against each other in `compare_battles.py`.

## When to reopen

Look at this again after 20 changes to the rules in a row in which the comparison found nothing that `cargo test`
had missed. The number is a reason to look, and does not decide anything. The cards have the count, from
[step 6](#when-you-change-a-rule). It begins with the first rule that changes after December 24, 2026, because nobody counted
before.
