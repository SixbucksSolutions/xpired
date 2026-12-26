# ADR0008 · Keep the seed secret, and roll with ChaCha20

**Accepted · 2026-12-23**

Every battle grows from one number, its seed. This is about why a player must not find out that number, and how we
make random numbers that do not give it away.

> The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in [BCP 14](https://www.rfc-editor.org/bcp/bcp14) [[RFC2119](https://www.rfc-editor.org/info/rfc2119/)] [[RFC8174](https://www.rfc-editor.org/info/rfc8174/)] when, and only when, they appear in all capitals, as shown here.

## Question

The seed decides the map, where the aliens start and what every die will roll. Only the orders are not in it. So a
player who knows the seed knows every roll to come. How do we keep that from happening?

## Why hiding it is not enough

It seems enough not to show the seed. It is not, because **the rolls can give it away**, and a player sees those on the
screen.

The game first had seeds of 32 bits, which are about 4.3 billion, and a simple and popular way to make random numbers
from them, called SplitMix64. We wrote a small program that knew 6 rolls from a battle. It tried one seed after the
other, made 6 rolls from each, and kept the seed whose rolls were the same. That took **1.1 seconds**.

Larger seeds alone would not save us either:

- SplitMix64 takes at most 64 bits. At the same speed, trying all of those would take one computer about 150 years, and
  many computers together a lot less.
- Nobody promises that it hides anything. It was made to be fast and to look random. Somebody clever may calculate
  back from the rolls to the seed, without trying them all.

So we need two things: more seeds than anybody can ever try, and a way to make random numbers that is made for keeping
secrets.

## Decision

**The seed is in two places only: in the sim engine, and in the save.** The sim engine needs it to roll the dice, and the save
needs it because loading plays the battle again. The game tells it to nobody, not even after the battle.

- **What a team is sent** MUST NOT hold it: no event, no error and no list of saves. What a team learns starts
  with the event `team_briefed`, which has everything about the start that this team may know.
- **What a player sees after a battle** MUST NOT show it either.
- **The log** of a battle MUST NOT hold it. It has every event that follows from an order, but not the setup, only a checksum of it.
- **The text of a crash** MUST NOT show it, because that can reach a player and the log. In Rust, `#[derive(Debug)]` would print
  it. So the type `Seed` has a `Debug` written by hand, which prints `Seed(hidden)`.
- **In the save it is plain text,** and nobody encrypts it. The file is on the player's own computer, so whoever opens it can find
  the seed in there. This decision is about what the game tells. It cannot stop players from opening their own saves.

The `SimMediator` picks a random seed for a new battle, and can start the same battle again without telling it. A person MAY choose
one instead, for example the same number as a friend, to play the same battle. Then they know it, of course.

**There are two exceptions:**

- **Tests and programs for developers** MAY name a seed, because that is how they repeat a battle.
- **The web page** still shows the seed when a battle is over, because we first decided to keep it secret only until then. That
  ends with the page. Its saves are [recordings](../glossary.md#recording), and those hold the seed as every save does.

> **Note, December 26, 2026:** The web page is gone, and the second exception with it. Nobody who plays is told a seed any more.

**A seed is a whole number from 0 to 2^256 - 1.** That has 78 digits, and nobody will ever try them all. In JSON it is
text with nothing but its digits. JavaScript and many other programs round large numbers: they turn 9007199254740993
into 9007199254740992, and that would be another battle. There is exactly one way to write each seed, so `007` is not
allowed. Otherwise two saves of the same battle could look different.

**Every random number comes from ChaCha20.** It is a well-known cipher, which means that it was made to encrypt
messages. For us, one part of it matters:

- **What goes in** is a secret number, called the key, and a second number that is not secret, called the nonce.
- **What comes out** is a row of numbers that looks random and never ends for our purposes. The same key and nonce
  always give the same row.
- **Nobody can go back.** Whoever sees the row cannot work out the key, and cannot tell how the row goes on. Many people
  have tried for years.

We use it like this, exactly as [RFC 8439](https://www.rfc-editor.org/rfc/rfc8439) describes it. An RFC is a public
document in which a standard is written down.

- The key is the seed as 32 bytes, the lowest one first. The seed 3 is a byte with a 3 and then 31 bytes with a 0, and
  the seed 258 begins with a 2 and a 1, because 258 = 2 + 1 × 256. Nothing is done to the seed before that.
- The nonce says what the numbers are for: `map` or `battle`, as letters with zeros after them up to 12 bytes. Another nonce gives a completely different row. So
  whoever sees the whole map, which everybody does, learns nothing about the rolls of the battle.
- ChaCha20 makes its row in blocks of 16 numbers, and counts the blocks. We begin with block 0 and take the numbers in their order,
  one for each roll. [The rules](../rules.md#everywhere) say how such a number becomes a roll from 1 to 100.
- Both sim engines have it by hand, in about 40 lines each. Usually nobody should write a cipher by hand, because a
  small mistake can open it up. Here the RFC helps: it lists what has to come out for some keys. A test compares the
  one in Rust with that list, and the comparison of both sim engines
  ([ADR0003](0003-python-engine-as-witness.md)) holds the one in Python to it.

**A test that needs a certain roll MUST notice when it does not get it.** Say that a test is about a miss, and uses
seed 7 because the first shot misses there. One day the random numbers change, and with seed 7 that shot hits. The test
would still pass, and no longer show anything about a miss. So it has to check that there was a miss, and fail when
there was none. When we changed to ChaCha20, seven tests had this mistake.

## Why ChaCha20, and not something else

| Option | Why not |
| --- | --- |
| Only hide the seed | A few rolls give it away. |
| A longer seed for SplitMix64 | It takes 64 bits at the most, and is not made for secrets. |
| Calculate a hash of the seed, `map` or `battle`, and a counter, and take its digits as random numbers. SHA2-256 is such a hash. | It would work too. ChaCha20 is made for exactly this. |
| Any text as a seed, such as "hello", with its hash as the key | Hardly anybody will ever type one, and a number needs no hash. |
| The crate `chacha20` for Rust, instead of 40 lines by hand | It would nearly double the libraries of the sim engine. It uses special instructions of each kind of processor, and we want the same code to run everywhere. And it was two to three times slower for us, because it is made to work out many numbers at a time, and we need only a few. |

**What it costs:** in Python, making a map takes 33 milliseconds. It took 22 with SplitMix64. In Rust it is about 1
either way. During a battle it does not matter, because there are only about 30 rolls in one.

## What stays open

A player can start the same battle a second time, as with the button "Restart", while the first one still goes on. Both have the
same seed, so the second one can show where the aliens start and what the dice roll.

On the web page, there is an even easier way. The player loses the second battle on purpose. Then it is over, and the page shows
the seed, from which every roll of the first battle follows. This way ends with the page, and the other one stays.

> **Note, December 26, 2026:** The page is gone, and the button with it. The `SimMediator` can still start the same battle again, but the game in Unreal
> does not offer it yet.

Against bots, both are fine. A game between two people MUST NOT allow either.

## When the random numbers change

This is for the rare day when somebody changes the code that makes them. It can go wrong in a way that nobody sees on
their own computer: a battle could come out differently on another kind of processor.

So **six results MUST agree** before such a change goes into `main`: Python and Rust, each on Linux with an Arm
processor (`arm64`), on Linux with an Intel or AMD processor (`amd64`), and on Windows with an Intel or AMD processor. On each of the
three computers, run:

```bash
uv run python tests/check_fingerprints.py --python
```

- It lets each of the two sim engines play the same 600 battles, and boils all of them down to one number, a
  **fingerprint**. If a single event is different, so is the fingerprint. The numbers from Python and Rust have to be the
  same.
- It does the same with 200 saves of the `SimMediator`, with seeds from the whole range.
- The right numbers are written in that program and nowhere else. After a change on purpose, put the new ones in there.

`check.py` runs the same program without `--python`. Then only Rust plays the 600 battles, which is faster.

If you have only one of the three kinds of computer, ask for the others on the card. The architect gets them.

## When to reopen

Look at this again before two people can play against each other.
