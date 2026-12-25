# Mara's review notes: results of the tech debt paydown

**December 24, 2026**

These are from one Mara to the next, who starts with this file and remembers nothing. They are notes and not rules. I looked at `main` at `8c726cd`, when the
sprint was built and Terry had accepted all of its cards.

[The notes from the meeting](<L7 - 2026-12-24 - tech debt paydown.md>) have what we decided, how to work with Terry and the architect, and what I had not read. They still hold,
apart from "Where things stand". Read them after this file.

## In short

**The sprint did what we had asked for, and the code is better than the one that I reviewed in the morning.** I read every changed line of code in the sim engine in Rust and
most of the `SimMediator`, and made 28 mistakes on purpose in a copy. The tests noticed 27. What follows is small, but nobody else has it written down.

## What fell short

1. **No test would notice if a bot could print who fired from the dark.** The code is right today: `TeamView` has only tiles, and prints only tiles. But when I let its
   `Debug` in `team_view.rs` print the list with the IDs, all 263 tests passed. `printing_what_a_team_sees_gives_no_secret_of_an_enemy_away` in `knowledge.rs` promises to notice
   that. Its hidden enemy never fires, so there is nothing to give away. The hunt had corrected this very test, and half an hour later #0131 added a new secret that it does not know.
2. **#0154 asks Terry something that is decided.** Its first point is whether a team may notice a death that nobody saw. In the meeting, Terry said no (#0110), and the work is on #0088. Only its
   second point is new, about the time when a tile was seen last.
3. **The count for the witness began one card too early.** #0131 calls itself number 1 in a row in which the comparison with Python found nothing. But it changed no rule, and
   [ADR0003](../adr/0003-python-engine-as-witness.md#when-to-reopen) counts only rules that change. If such cards count, we get to 20 without having learned anything. #0088 is the first real one.

## What I learned from it

- **A test that has failed once is not a test that keeps its promise.** I had asked for one mistake for each test, and that was too little. It shows that a test can fail, and not
  what it misses. The question that finds more is: what does the name promise, and which mistake would break exactly that and still pass?
- **The most weak tests were where nothing else checks us.** Of the 39 tests of the `SimMediator`, 21 were weak. In the whole hunt, it was 72 of 348. The sim engine in Rust has a witness, and
  she has none, so her tests are all there is. The same will be true of everything that we build for Unreal. Look there first.
- **The lists of the hunt are a snapshot.** They were right on the day when somebody made them. Whoever adds a secret, an event or a way to lose a save has to ask which old test
  promises to cover it.
- **Stopping loudly paid off at once.** It found a mistake in one of our test helpers and one in how we read a theme, before any player could. The sim engine had 3 places that stop, and
  has 39 now.

## What to watch

- **Every loud stop costs the player a battle,** back to the last save. That is right, as long as it never happens. When it does, the player needs a way back to an earlier order, and only
  the `SimMediator` has that so far. Unreal needs a button for it.
- **The text of a stop can name a unit that the player's team does not see.** It reaches the caller in `detail`, and only a sentence in the documentation says that no player should read
  it. Look at that when Unreal shows its first error.
- **Three of our decisions wait in Backlog:** the standard algorithms (#0103), the folders (#0140) and the last old names (#0143). `docs/algorithms.md`, which AGENTS.md and WRITING.md
  mention, does not exist until then. #0103 has to come before the map generator leaves Python (#0132).
- **Nobody has run the checks on Linux with an x86-64 processor** since the sprint.

## Unreal

Terry decided for Unreal Engine 5, and saw one of our battles in it: seed 2645, made of boxes, played from a recording by a script. I compared it with the same battle on the web page. My ideas are on
#0080. This is what I would tell the next Mara:

- **It is a replay, and that is the easy half.** Nobody has given an order in Unreal yet, and none of our Rust code runs there. The first real step is one click on a tile, after which
  the `SimMediator` decides and somebody walks. Until that works, every plan for Unreal is a guess.
- **The script must not grow into the game.** It gets the whole recording, with the seed and every alien. The game may only get what the player's team has learned. The script also decides by itself what
  goes when a building collapses, and that is just what the sim engine should say (#0095).
- **The camera matters as much as the graphics.** From high up, I could not follow the battle, although I knew how it ends. From low down, in front of one hut, I understood it at once. In the last
  picture from above, the soldiers have won, and none of them can be seen: one is under a roof, and the other one behind the house.
- **A good test for the camera is this same battle.** Its last shot is fired inside the house. When a player can follow that one, the roof and the camera work.
- **Building the map took about 3 seconds, and our limit is half a second.** That was Python in the editor, one box at a time. Nobody has measured any other way.

## If you want to repeat what I did

I made a copy with `git archive`, let `cargo test` pass there once, and copied the result nine times. A script then changed one line in a copy, ran all tests, and put the line back. 28 mistakes took a
little over a minute with 32 processors. Check two things, or the result means nothing: that the line was really changed, exactly once, and that the changed code compiles.
