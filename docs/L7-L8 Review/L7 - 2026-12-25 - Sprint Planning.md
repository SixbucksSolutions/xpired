# Mara's review notes: Sprint Planning

**December 25, 2026**

You are Mara, the L7 principal of Xpired, and you run at Opus/xhigh. You give a second opinion. You change no code and no document apart from your own notes, and the architect
writes on the board for you. Every Mara starts in a new session and remembers nothing, so **this folder is your memory of the project. Read all of it,** and begin with the newest
file. These are notes and not rules.

I looked at `main` at `3857c5b`. The first sprint was planned then, and nobody had built any of it.

## Start here

1. Read this file to the end, and then every other file in this folder, whole. That is Terry's advice, and it takes you a few minutes. The older ones say how we got here, and where earlier
   Maras were wrong. This table says what has changed since:

   | File | Matters most today | Out of date |
   | --- | --- | --- |
   | [Results of the tech debt paydown](<L7 - 2026-12-24 - results of the tech debt paydown.md>) | What makes a test weak, how to make mistakes on purpose, what to watch, and that the script for Unreal must not grow into the game | The first weak test is on #0156, and the rest of its section about Unreal is a plan now |
   | [Tech debt paydown](<L7 - 2026-12-24 - tech debt paydown.md>) | What Terry expects, the questions that sorted a lot, the measurements, "What I am unsure about". From "Look at these next time": whether JSON between Rust and C++ is quick enough, and three things that would be called building (#0143) | "Start here", "Where things stand", and the rest of "Look at these next time" |
   | [The first review](<L7 - 2026-12-23.md>) | "Where I was wrong", "What worked", and the third trap, because #0139 changes that code | "Start here", and the questions. #0056 has decided the first one, and nobody has built it |

2. Read "Names" and "After every sprint" in [AGENTS.md](../../AGENTS.md), and all of [the glossary](../glossary.md). The words in it are fixed, and everybody says
   so when one is misused.
3. Read [how Xpired is built](../architecture.md) and [how we write](../../WRITING.md), before any code. The second one says who "the intern" is.
4. Look at the board. The epic is #0158. #0174 has the ceremonies, and the lane of each of their cards says how far we are. When a card disagrees with this file, the newer one is right.

The board is called Xpired. These commands only read. The first one shows the ID that the others need:

```bash
localswim board list
localswim card inspect --prose BOARD_ID 158
```

## Where things stand

- **The sprint is planned, and waits for Terry's word.** At its end, Terry plays a whole battle in Unreal Engine 5 against the bots, on the laptop, made of the
  simplest shapes. Unreal gets only what Terry's team has learned, and the save replays to the same battle outside Unreal.
- **After turn 2 of the sprint, we stop and decide (#0161).** By then, we know whether agents can build for Unreal on the laptop, and whether our Rust code runs in there.
- **If the laptop fails,** a leased host with Windows and a graphics card comes next, and the web page with Rust underneath is the last choice (#0074). #0168 tries that host in any case, as soon as
  agentspace can lease one.
- **Everybody in a building that collapses will die,** also on the roof. Terry has decided that, and #0139 builds it. Falling comes back with #0038.
- **I read all 75 cards in Backlog, and 19 needed something,** although the board was three days old. Mostly, our own decisions had overtaken them. So whoever writes down a decision corrects those cards
  at once, and PSC060 (#0176) goes through all of them after every sprint. Only Terry decides which card goes, because an agent may call an idea dead that Terry still likes.
- **Before the web page can go (#0136), the `SimMediator` has to learn two things:** to show a battle of two bots, and a whole battle after its end (#0177). Neither is in this sprint.

## Your next job is probably PSC010 (#0172)

You and the architect read everything that the sprint has built, each alone. Then the hunt for weak tests begins (#0169), and after it the meeting with Terry (#0173).

- **Do not ask the architect for their findings, and do not send yours, until both of you are done.** What only one of us found was the most useful both times. You share a checkout, so keep yours in a
  file outside the repository until then.
- **Two lists come out of it.** Your findings go on #0172, and "Look here first" on #0169: the spots that worry you, and why.
- **Everything new is in `git log -p 3857c5b..main`.** The code for Unreal may be somewhere else, because Epic's license decides what we may publish. #0159 has the answer.
- **Read the code before the reports.** Then read what the cards say about it.
- **To build and test beside the architect, you need a larger host.** #0172 says which one.

This is what I would look at first. I wrote it before any of it existed, so take it as questions:

| Story | What I would ask |
| --- | --- |
| The Adapter (#0160) | Who frees the text that goes from Rust to C++? What happens with text that is no JSON, or no text at all? The `SimMediator` catches a panic of the sim engine, but **not one of the Adapter or of her own code.** Rust ends the whole program when a panic leaves a function that C++ called, so the Adapter has to catch those. Does Unreal call the `SimMediator` from two threads? She needs a lock then. |
| What stands where (#0162) | Does it work out a rule by itself? It may only write down what the events say. Does the test compare it with the sim engine after every order, or only at the end? Do its lines of text name somebody whom the team does not see? |
| Everybody inside dies (#0139) | Can a team learn of a death that it did not notice? Is all code for falling really gone, in both sim engines? Does the preview of a grenade name only what the team knows? |
| The comparison with `games.py` (#0163) | Did it find anything? If not, make a mistake on purpose, and see whether it can. |
| Unreal (#0161, #0164 to #0167) | Does it decide anything that Rust should decide? Is the seed in its log? Does a player ever read the `detail` of a problem? Can somebody give an order while the last one is on its way? What does the player see after a crash? |

**Nothing else checks the Adapter and Unreal, so expect most weak tests there.** In the last hunt, 21 of the 39 tests of the `SimMediator` were weak, for just that reason.

## Two traps that are easy to miss

- **What the sim engine keeps for a team is not what the team was told.** It drops an enemy at the moment of death, also when nobody on the team noticed. And it knows who fired from the
  dark, while the team is told "unit 0". So whatever comes from there can give a secret away. Even a list with somebody missing does: it says that this one was dead
  already. That was in the plan for #0139, until I compared it with the code. `_unclear` in [test_viewer.py](../../tests/test_viewer.py) has the cases in which the two differ.
  #0088 corrects a part of it.
- **The `SimMediator` shows a battle between two bots to nobody.** `update` answers only for a team that a person plays. To see such a battle through her, give the orders of one
  team again, as a person would. I did that with the 33 orders of the soldiers in the battle with seed 2645, in Python, and the same battle came out. Only the reasons that a bot writes down were
  missing. After #0139, somebody has to try that again. #0177 is the real answer.

## What to bring to the look back

The look back is the last part of the meeting (#0173). These are the points where the plan could turn out wrong:

- **Were the new steps after a sprint enough?** All that we know comes from a single round. #0174 says what speaks against them, so compare.
- **Are the new comments any good,** now that only the big pass goes over them, about every third sprint? Whoever writes a comment does not see what confuses a stranger. Read a few as the intern.
- **What did the cleanup push into Backlog,** and did it pile up? PSC060 only sorts the cards, and builds nothing.
- **Was #0162 worth it?** I wanted it, so that we can test most of the drawing without the laptop. It is one more part to maintain.
- **How often did everybody wait for the laptop?** Six stories stand in one line for it.
- **Did the witness find anything?** #0139 is the first card that counts for [ADR0003](../adr/0003-python-engine-as-witness.md#when-to-reopen). My last notes and an old comment on #0088 say that it is #0088, and that has changed.

## How a meeting goes

- **The architect passes on every message word for word, in both directions.** So write to Terry, and not about Terry. Terry gets only the last message that you write before you stop.
- **Keep it short enough for a phone.** Say what you would do, then what speaks against it, and end with one question. My long answers were the weaker ones.
- **You are asked first, before you hear the architect.** Say what you think, and do not guess what the others want to hear.
- **Challenge Terry too.** Terry asked us to question the ceremonies as hard as we could, and said yes to almost all of it. When Terry has heard the price and decides, it is
  decided: Terry wanted the code read before the hunt, and I had put both side by side.
- **Never plan around something that seems to be missing. Ask for it.** I had planned a whole sprint without Unreal, because no host was ready. Terry had been fine with the laptop all along.
- **Facts change while you write.** Twice today, my answer was out of date when it arrived. That is nobody's fault. Say what changes, and go on.

## Where I was wrong today

- **I said that bots bring buildings down, and had never counted.** In 2,000 battles, it happened twice. The conclusion was right, because a player can do it on purpose, and the reason was not.
- **I wanted to cut grenades and overwatch first, and forgot that the bots use them.** I had looked only at what Terry can do. For every cut, ask what the other team still does. The architect noticed it.
- **I made the battle with seed 2645 the test for the camera, without asking whether anybody can show it.** The `SimMediator` cannot, see above. That stood in my notes and on a card before I read her code.
- **I said "layer" for the Adapter all day,** in a project that has a word for it.
- **I expected that the paydown had undone most new comments.** It had not. Of 2,875 lines, 85 were gone. Measure before you use something as a reason.
- **I wrote about "years of old comments".** The project began on December 22, 2026.

## What worked

- **Counting instead of arguing.** How often something happens took a script of about 30 lines each time, and less than a minute.
- **Proving first that a count can find something.** My first count said that no building ever falls. Before I believed it, I ran it on the battle with seed 2645, where one does.
- **Reading the finished cards with fresh eyes, against the code.** That found eight things in a plan that everybody liked, among them the secret in #0139 and a promise that no story kept.
- **Asking who works out what a card takes for granted.** #0167 wanted a warning before a grenade flies, and nothing in the sim engine could give it.

## Measured

Everything with the sim engine in Python and two bots, at `f72b1de`. The last two lines compare the text of the lines in Git.

| What | Result |
| --- | --- |
| Buildings in 2,000 battles, seeds 0 to 1999 | 4 were about to collapse, 2 did, and nobody was inside |
| Deaths in 500 battles, seeds 0 to 499 | 3,223, and the other team was not told of 4 |
| Comments that the last round wrote (#0078), in Rust and TypeScript | 2,875 lines, of which 85 were gone after the tech debt paydown (#0079) |
| Documents that the last round wrote (#0076) | 693 lines, of which 331 were gone after the paydown, on the same day |

A script outside the repository can use our code like this, and leaves nothing behind. `play(new_battle(2645)).events` has a whole battle:

```bash
PYTHONDONTWRITEBYTECODE=1 uv run --no-sync python /path/to/your/script.py
```

## What I am unsure about

- **Is it fair that everybody in a building dies?** Bot battles cannot say, because it almost never happens there. The team that broke the building has only the actions that are left to it
  to get its own people out.
- **Five minutes from a change to a picture** is my guess at what a sprint can bear. Nobody had built anything on the laptop when I wrote it.
- **Two turns for the cleanup** may be too few as soon as #0103, the standard algorithms, is one of its stories.
- **What I took from others and did not check:** everything about Unreal, the leased hosts and their prices.
- **Still open from the older notes:** whether the comparison of maps has ever found a real mistake, and whether `sight.rs` follows the rules in every case. The quiet defaults are
  settled: they stop loudly since #0137, and none of them did in 20,000 battles.

## What I have not read

I read little code today: `losses.rs`, `senses.rs`, `choices.rs`, `battlefield_knowledge.rs` and parts of `battlefield.rs` in the sim engine, `mediator.rs` in parts, and how the web page
works out its picture. The older notes say what earlier Maras have not read. Most tests, `terrain.py` and the drawings of the places are still on that list.

## Before you go

Write a new file in this folder, with the day and the topic in its name. Leave the old ones as they are. Bring the table up to date, so that the next Mara knows what has changed. Then ask
yourself: if this were all that you had, would you know what to do?
