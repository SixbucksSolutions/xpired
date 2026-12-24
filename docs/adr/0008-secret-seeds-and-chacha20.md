# ADR0008 · Keep the seed secret, and roll with ChaCha20

**Accepted · 2026-12-23**

> The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in [BCP 14](https://www.rfc-editor.org/bcp/bcp14) [[RFC2119](https://www.rfc-editor.org/info/rfc2119/)] [[RFC8174](https://www.rfc-editor.org/info/rfc8174/)] when, and only when, they appear in all capitals, as shown here.

## Question

One seed decides everything about a battle that nobody orders: the map, where the aliens start and every
roll to come. Whoever knows it, or can work it out, knows all of that. How does it stay a secret, and still
let a battle be played again exactly?

## Decision

**Nobody is told the seed before the battle is over.**

- What a team is sent MUST NOT hold it: no event, no error and no list of saves. What a team learns starts
  with `team_briefed`, which has everything about the start that this team may know.
- The text of a crash MUST NOT show it, because that can reach a player. In Rust, `Debug` hides it.
- Recordings and saves hold it, because a replay needs it.
- The server or the `SimMediator` picks a random seed, and can start the same battle again without telling it.
  A person MAY type one.

**A seed is a whole number from 0 to 2^256 - 1.** In JSON it is text with nothing but its digits, because
JavaScript and many other programs round large numbers. There is exactly one way to write each.

**Every random number comes from ChaCha20**, as in [RFC 8439](https://www.rfc-editor.org/rfc/rfc8439).

- The key is the seed as 32 bytes, the lowest one first. Nothing hashes it.
- The nonce says what the numbers are for: `map` or `battle`. Whoever sees the whole map learns nothing about
  the rolls.
- Both sim engines have it by hand, in about 40 lines each. The numbers of the RFC test the one in Rust, and the
  comparison ([ADR0003](0003-python-engine-as-witness.md)) holds the one in Python to it.

**When random numbers change, six results MUST agree** before the change goes into `main`: Python and Rust,
each on Linux/arm64, Linux/amd64 and Windows/amd64. `uv run python tests/check_fingerprints.py --python` gives
both results of one computer: a fingerprint of 600 battles, and a hash over 200 saves of the `SimMediator`, with seeds from
the whole range. The right numbers stand in that program and nowhere else. `check.py` runs it on every computer without `--python`, and
then Rust plays the 600 battles too.

A test that rests on a seed MUST fail when what it needs does not come up with that seed. Seven tests passed
or would have passed without showing anything when the numbers changed.

## Why

Hiding the seed is not enough. With SplitMix64 and seeds of 32 bits, a small program found the seed among all
4.3 billion from 6 rolls that a player sees on the screen, in 1.1 seconds. SplitMix64 takes 64 bits at the
most, and promises nothing about secrets. ChaCha20 is made for them.

A roll takes longer in Python, so making a map takes 33 milliseconds there and not 22. In Rust it still takes
about 1. A battle rolls only about 30 times, and loading one makes no map.

| Option | Why not |
| --- | --- |
| Only hide the seed | A few rolls give it away. |
| A longer seed for SplitMix64 | It takes 64 bits at the most, and is not made for secrets. |
| SHA2-256 over the seed, the purpose and a counter | It would work too. ChaCha20 is made for exactly this. |
| Any text as a seed, with its hash as the key | Hardly anybody will ever type one, and a number needs no hash. |
| The crate `chacha20` for Rust | It would nearly double the crates of the sim engine, runs other instructions on each processor, and took two to three times as long for a roll, because we need one block at a time. |

## What stays open

Whoever starts a copy of a battle and loses it quickly is told the seed, and then knows every start and roll of
the original. That is fine against bots. A game between two people MUST NOT allow it.

## When to reopen

Look at this again before two people can play against each other.
