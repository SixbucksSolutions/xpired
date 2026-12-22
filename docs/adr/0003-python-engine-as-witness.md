# ADR0003 · Keep the Python engine as a witness

**Accepted · 2026-12-22**

> The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in [BCP 14](https://www.rfc-editor.org/bcp/bcp14) [[RFC2119](https://www.rfc-editor.org/info/rfc2119/)] [[RFC8174](https://www.rfc-editor.org/info/rfc8174/)] when, and only when, they appear in all capitals, as shown here.

## Question

Wave 2 brings a faster engine, probably in Rust. What happens to the Python engine then?

## Decision

It stays, and it checks the new one. Both engines play the same battles, and every battle
has to come out the same.

- Given the same setup and orders, both engines MUST produce the same events, in the same
  order and with the same numbers.
- A change to the rules MUST reach both engines in the same commit.
- `./check.ps1` MUST compare the two engines, and MUST fail when they disagree.
- A difference MUST be fixed or explained before a push. Neither engine is right by
  default: the written rules decide, and the wrong engine is fixed.
- The faster engine MAY add things that do not change an event, such as other ways to
  store or search the map.

## Why

Two engines written separately rarely make the same mistake. A bug in one of them shows up
as a battle that ends differently, along with the first event that went wrong.

This works because a battle has one seed, uses only whole numbers and records everything
that happens. Python also stays the quickest place to try out a new rule.

The price is that every rule is written twice.

| Option | Why not |
| --- | --- |
| Drop the Python engine | Nothing independent would check the new one. |
| Compare only saved recordings | They go out of date with every change to the rules, and somebody has to make new ones with the engine under test. |
| Keep Python, but let it fall behind | A witness that disagrees for known reasons gets ignored. |

## When to reopen

Look at this again if writing rules twice slows the project down more than the bugs it
catches would.
