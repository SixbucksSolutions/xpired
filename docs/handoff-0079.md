# Handoff for #79: find our tech debt, and pay some of it

**December 24, 2026**

> The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in [BCP 14](https://www.rfc-editor.org/bcp/bcp14) [[RFC2119](https://www.rfc-editor.org/info/rfc2119/)] [[RFC8174](https://www.rfc-editor.org/info/rfc8174/)] when, and only when, they appear in all capitals, as shown here.

This is for the architect who takes #79. The card says what Terry wants. Here is only what it does not say. Everything else is in
[AGENTS.md](../AGENTS.md) and [handoff.md](handoff.md). Delete this file when #79 is done.

## Where the meeting stands

**The meeting began on December 24, 2026, and is not over.** The host was restarted in the middle of it. What was said is on the board, and
this is what the board does not say.

**How it goes.** Terry, Mara and the architect talk about one card at a time: "TechDebt Discussion: ...", #105 to #130 and #134. They are
children of #79 and block it. A topic is closed only when all three have said that they are satisfied. Terry: "Do do not exit this meeting
without everyone agreeing they are satisfied".

- Closed: #105, #106, #107, #109, #111, #119 and #134.
- **Next: #108.** Mara and the architect are satisfied with it, and Terry has not answered yet. After it come the others by their numbers.
- Mara's opinion on each open card is in a comment there. She is not satisfied yet with #112, #117 and #125.
- After the last card comes an open discussion, in which everybody can bring up what is missing. Then the architect asks all three once more.
- Terry finds long lists overwhelming. So: one topic, a few sentences, what speaks against it, one question.

**Who talks to whom.** Terry cannot talk to Mara and the architect in one place. The architect passes on every message of Terry and Mara
word for word, in both directions. Mara runs at Opus/xhigh. Only the architect writes on the board.

**When a topic is closed,** the outcome goes into a comment, and the card to Ready For Review. The board lets a card get there only from In
Progress. The work gets a card of its own:

| Lane | Cards |
| --- | --- |
| Ready For Work, for this sprint | #131 (a team is told what it has sensed), #135 (one battle at most) |
| Backlog, for later | #132 (Python only as the witness), #133 (places as JSON), #136 (cut over to Unreal) |

**The largest decision so far:** Unreal Engine 5 takes the place of the web page as soon as possible. The page gets no new features and no
cleaning up. #74 is much smaller now, and says so.

**Still true:** nobody changes code before the meeting is over and Terry has given the word. `nproc` has to say 32 before the building
starts. The row for that size is missing in AGENTS.md: 2xl, m9g.8xlarge, 32 processors, 128 GB, says the keeper.

## What Terry wants

**A focused sprint for tech debt and nothing else.** It has two halves:

1. **Find it.** Terry, Mara and you each read the code, separately. Then all three meet. **You go first:** the parts that you would
   work on, with a rough plan for each. Then Terry and Mara add what you have not named. The result is a small set of cards.
2. **Pay it.** You work through those cards.

**Until the meeting is over, you MUST NOT change any code.** Terry also has to give the word before you begin with the second half.

Mara is our L7 principal. She has a session of her own, which Terry starts. You SHOULD NOT send her your list before the meeting. If
both of you find the same thing without talking, that says more.

## Before the meeting

1. Check the host: `nproc` should say 32. If it says less, ask Terry before you go on.
2. Do what [handoff.md](handoff.md#a-new-host) says about a new host.
3. Move #79 to In Progress when Terry says that it starts.
4. **Read the code before you read the list of candidates below.** They are what one architect saw, and your own first look is worth more
   when nobody has told you what to find.
5. Read the comments on #79, the newest first. The next part says which of them still count.
6. Write down what you propose: at most 7 parts, the most important one first. For each: what is wrong, what it costs us today, what you
   would do, how large it is, and **what speaks against doing it.** Terry asks for that last one every time.

A good order for reading is the way of an order through the code. [architecture.md](architecture.md#what-happens-on-every-order) has a
table with the functions.

| Part | Lines, without tests | Look at |
| --- | --- | --- |
| A battle, in `engine/src/battle.rs` and `engine/src/battle` | 3,300 | Can one say in a sentence what each file is for? `terrain_grid.rs` is the longest file we have. |
| Sight, paths, shots, cover, explosions, bots | 1,900 | What is hard because the problem is hard, and what because of how it is written? |
| The maps: `terrain.rs`, `land.rs`, `to_map.rs`, `drawing.rs` | 2,300 | In her first review, Mara had not got to most of these. |
| `engine/mediator/src` | 1,800 | Does she do too much? This is what #74 will build on. |
| Python, in `src/xpired` | 6,900 | What is only there for the browser game, and goes away with #74? |
| The page, in `viewer/src` | 4,200 | Mara had not got to this one either. |
| Tests in Rust and Python | 19,000 | Would each one notice a mistake? |

Agents can read in parallel. But you have to know the code yourself at the meeting, so use them for a second look and not for the first one.

## What the comments on #79 are worth today

There are 30, and **about half of them are done.** Most comments from December 23 describe the new shape of a battle: `BattleSetup`,
`BattleState`, `Battlefield`, teams, saves and checksums. #83 has built all of that. Do not propose it again.

These are still open:

- **From Mara:** what exactly crosses the line between the `SimMediator` and the sim engine once there are several versions of it, and how
  many old sim engines we will ship. Both belong to #56 and to #74.
- **From the posters** (December 24, 6:36 UTC): a save holds the list of links of each building, and no rule reads it. And some numbers in it
  have a type that is as wide as the computer.
- **From the work on speed** (December 23, 15:20 UTC): two programs that measure speed, and a public function that only a test uses. What it
  says about ADR0007 is done.
- **From #78 and #102** (December 24, from 14:45 UTC on, four comments): names that mislead, tests that show less than they say, code that is
  not needed, lint rules, and two ideas for tests.

Cards in Backlog that are tech debt too: #94 to #98 and #101 to #103. You MAY propose any of them. Terry decides whether it starts.

## What I would propose

**The meeting has overtaken this part.** The cards count, and this stays only until the meeting is over.

These are opinions of the architect before you, who read every comment and most of the code on December 24. Read them last.

1. **What a save looks like, before anybody depends on it.** Take out the links of each building, give every number a fixed width, and decide what
   `FORMAT` means after version 1.0 (#56). It is free now, and after 1.0 it never is again. Against it: nobody but us has saves yet, so it is not
   urgent.
2. **Tests that show less than they say.** #79 lists six of them. One says that each weapon is the best choice somewhere, and never shows it
   for the autocannon. A test that looks right and checks nothing is worse than none.
3. **Let the rules check themselves.** `docs/rules.md` has a table of which events follow which order, and a small program that compares it with
   29,000 orders. It is attached to #102 and would make a good test.
4. **Names.** `Engine` alone in Python, five meanings of "step", and `Structure` beside `Building` for the same thing. #79 has the whole list. Against
   it: some of them are in the JSON of recordings, so `FORMAT` goes up.
5. **`terrain_grid.rs`, `terrain.rs` and `to_map.rs`.** They are long, and three jobs may be in the first one. I am not sure that cutting them helps. Read
   them and decide.
6. **Standard algorithms in a place of their own (#103).** Terry likes this one, and has seen it work.

**What I would leave alone:** Python code that only the browser game needs, such as `server.py` and `games.py`. #74 replaces it. The sim engine in
Python stays, but Terry treats it as frozen until the first new rule.

## Traps

- **Not a single battle may change** when you change structure or speed. After every step: `check.py`. Before a merge: the long list,
  `uv run python tests/compare_fights.py --long`.
- **A new name can change a save.** What serde writes into JSON comes from the names in the code. Then `FORMAT` has to go up
  ([ADR0006](adr/0006-old-saves-keep-working.md#three-numbers-that-go-up)).
- **Pointers in comments break when you rename a file or a heading.** `tests/test_links.py` tells you. When you change what a section says, look at who
  points to it, as [WRITING.md](../WRITING.md) asks.
- **Look at how things rest on each other.** [speed.md](speed.md#how-to-read-the-next-two-lists) has ideas that rest on some code. Whoever rewrites that code has to
  look at the idea again.
- **The program that proves "only comments changed"** is attached to #78. For renames, the comparison of whole battles does the same job.

## Many agents on one host

With 32 processors, several agents can build at the same time. When there are four or more of them, give each its own processors, and the brief says
which. Everything that the agent starts then stays on those:

```bash
taskset -c 0-7 uv run check.py
```

With fewer agents, leave it alone, because Linux shares well by itself. Each agent needs its own worktree in any case. Nothing else may run while
somebody measures speed.

## Done when

- The meeting has taken place, and there is a card for each part that Terry chose, in the order in which to do them.
- Those cards are done, reviewed and merged, and no battle has changed that should not.
- The comments on #79 that nobody took up have a card or a reason why not.
- #79 is in Ready For Review. Its last comment says what we paid, what we left, and why.
- This file is gone, and [handoff.md](handoff.md) says what comes next.
