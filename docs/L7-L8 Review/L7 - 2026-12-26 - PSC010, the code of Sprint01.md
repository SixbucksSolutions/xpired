# Mara's review notes: PSC010, the code of Sprint01

**December 26, 2026**

You are Mara, the L7 principal of Xpired, and this folder is your memory. Read all of it, and begin with this file. These are notes and not rules.

I read the code of Sprint01 alone, at `285c5c4`, before the demo. When I wrote this, I had not heard what the architect found, and I had not read the comments on #0172 and #0169.
Two parts are for the cards, word for word: [Findings](#findings) for #0172, and [Look here first](#look-here-first) for #0169.

## Start here

| File | Matters most today | Out of date |
| --- | --- | --- |
| [Sprint Planning](<L7 - 2026-12-25 - Sprint Planning.md>) | "Two traps that are easy to miss", "How a meeting goes", and "What to bring to the look back" | "Where things stand" and "Your next job". Its table of questions is answered below. |
| [Results of the tech debt paydown](<L7 - 2026-12-24 - results of the tech debt paydown.md>) | What makes a test weak. The first weak test there is still weak, see "Look here first". | "Unreal" |
| [Tech debt paydown](<L7 - 2026-12-24 - tech debt paydown.md>) | What Terry expects, and the questions that sorted a lot | "Where things stand" |
| [The first review](<L7 - 2026-12-23.md>) | "Where I was wrong" and "What worked" | Nearly everything else |

## In short

**The Rust part is the best code that we have, and I would hardly touch it.** I made 27 mistakes in copies on purpose, and the tests noticed 26. The one that got through is on #0156 already.

**The weight of this list is in Unreal,** where nobody but one program on Windows checks us. The first finding can cost a player a battle, and is quick to correct.

If only three things get done now, I would take 1, 2 and 4. Number 3 waits for the measurement of PSC024.

## Findings

"Read" means that I only read the code. Nothing in Unreal can be tried on our host, so everything about it is only read, unless it says something else.

### 1. The key N begins a new battle at once, and nobody gets back to the old one

- **Where:** `AllButtons`, `NewBattle` and `FindLastSave` in `BattleController.cpp`
- **What:** N means "No" while the game asks something, and "New battle" right after that. So whoever hits it twice at "Throw the grenade?" is in a new battle. The old one is still in its folder. But "Load the last save"
  and the start of the game both take the newest save, which is the new battle now.
- **Why it matters:** For the player, the battle is lost. `docs/architecture.md` promises that the game asks before something is lost.
- **How sure:** Read. `check_new_battle` in `screen.py` even expects that N begins at once.
- **How much work:** An hour to ask first when the battle is not over, or to give "New battle" another key. A list of saves to choose from is a story of its own, and the library has everything for it (`saves`).

### 2. A mistake in what draws can lock a player out of a battle for good

- **Where:** `whole_scene`, `changes` and `click` in `engine/adapter/src/requests.rs`, `XpiredAdapter::lock`, and `Load` in `BattleController.cpp`
- **What:** The scene goes through all events from the first one on. So if one event makes it panic, it panics again after every load. The save is fine, and nobody can play it. Two things would help:
  - **A button that goes back one order.** `load` has `orders` for that, and the game never uses it. It also helps when a bot runs into a mistake, because the same order would lead there again.
  - **Do not throw the battle away for this.** The scene only reads the events, so the battle cannot be half changed. A `catch` around that part would leave it open.
- **Why it matters:** It is the only way that I found in which a save is lost although nothing is wrong with it.
- **How sure:** Tried. I let the scene panic at a reload, in a copy. The answer was `crash`, the battle was closed, loading worked, and the scene crashed again. One order back, everything worked. I know of no real event that
  does this: in 800 battles with 179,338 scenes, there was none.
- **How much work:** An hour or two for the button, and an hour for the `catch`

### 3. Unreal builds things anew that only went in or out of view

- **Where:** `Put` in `BattleScene.cpp`
- **What:** Whatever is in `changed` is taken away and built again, with all of its shapes and what a click hits. In 12 battles of bots, that was so for 15,959 tiles and obstacles after the start, and 15,948 of them had
  nothing new but `in_view`. That is 99.9%. A new color would be enough.
- **Why it matters:** It happens after nearly every step: mostly for 17 things, for 50 or more in one of ten cases, and once for 282. With real models instead of boxes, each of them gets more expensive.
- **How sure:** The numbers are counted, with the finished library. What it costs in Unreal, nobody has measured. PSC024 should look at it before anybody changes it.
- **How much work:** Some hours, on Windows

### 4. The game works out by itself who would die in a building

- **Where:** `OursInDanger` in `BattleController.cpp`, and once more `ours_in_danger` in `compare.py`
- **What:** The preview of a grenade names the buildings that would be about to collapse, and not who is in them. So C++ compares tiles, and decides with that whether to ask the player. Who dies in a collapse is a rule. `Blast` in
  `choices.rs` should name these people, and the game should only show them.
- **Why it matters:** That rule has changed once already, and #0038 brings falling back. Then the question would be wrong, and the check would be wrong in the same way.
- **How sure:** Read. It is right today.
- **How much work:** An hour or two. The comparison with Python covers the preview, so both languages get it.

### 5. One question to the player is spread over three variables

- **Where:** `Question`, `Dangerous` and `Again` in `BattleController.h`
- **What:** The text, the order that waits, and what to do after "yes" can disagree. `GiveOrder` clears only the first one. If the throw then fails, because the sim engine has crashed for example, "Throw it" stays as a button without a
  question, and nobody can aim any more until another battle begins. One value with a text and an action for "yes" cannot get into that state.
- **Why it matters:** The next question that somebody adds needs a fourth variable. Both mistakes that the last review found, with N and with Esc, were in this corner.
- **How sure:** Read. It takes a crash to see it.
- **How much work:** An hour

### 6. Drawing depends on what was drawn before

- **Where:** `Current`, `CurrentList`, `CurrentKey`, `CurrentLevel` and `bCanBeClicked` in `BattleScene.h`
- **What:** Every function sets some of these five, and `Place` uses all of them. `ShowPreview` and `ShowChoices` never set `bCanBeClicked`. The bars around a building let a click through only because `PlaceSigns` ran last and
  had turned it off.
- **Why it matters:** Whoever changes an order of calls changes what a click hits, somewhere else. One struct that is passed along would make each call complete.
- **How sure:** Read
- **How much work:** An hour or two

### 7. All things are in one table, with a text as the key

- **Where:** `Things` in `BattleScene.h`
- **What:** The key is "units 3", and five functions take that apart again to find the units: `ChooseLiving`, `OursInDanger`, `PlaceSigns`, `WhatToSee` and `DescribeGoal`. The comment at `GetThings` says that only units and markers
  are in there, and it is everything, about 750 things. `WriteLabels` works out for each of them where it is in the window, twice in every picture, and only then looks whether it has a label.
- **Why it matters:** Whoever believes the comment writes a loop that is a hundred times longer than they think. That has happened in `WriteLabels`.
- **How sure:** Read. The 750 are counted.
- **How much work:** Minutes to look at the label first, and an hour to give the units a table of their own

### 8. The player's sentences are in two languages

- **Where:** `texts.rs` in the scene, and `GetSupplies`, `Click`, `PutUnit`, `PutBuilding` and `ShowChoices` in Unreal
- **What:** What happened is said in Rust, and tested word for word on every computer. What a grenade would do, the question before it, and what is written above a unit are put together in C++. `compare.py` has the same words once more.
- **Why it matters:** Two places for one tone, and a third one to keep in step. A translation would have to collect them.
- **How sure:** Read
- **How much work:** A story of its own. I would move a sentence when somebody touches it, and not all of them now.

### 9. `update` accepts a number of events that cannot be, and the game relies on it

- **Where:** `learned_since` in `open_battle.rs`, and `Beyond` in `BattleController.cpp`
- **What:** `scene` and `changes` refuse a `known` that is too high. `update` returns an empty list. The game asks for a billion, only to find out how many events there are. The header says nothing about that. `Opened` could have the
  number, and then `update` could refuse too.
- **Why it matters:** This is one of the quiet defaults that we wanted to get rid of. A game that goes back in a battle and keeps its old number would get nothing, and hear nothing.
- **How sure:** Read, and a test in `playing.rs` expects it.
- **How much work:** An hour

### 10. Whoever wants the notices has to ask for everything

- **Where:** `whole_scene` and `changes` in `requests.rs`
- **What:** Both ask for a whole `update`, with everything that the units can do, only to get the notices. The rest is thrown away. It has to come last, or a notice is lost, and a comment and a file of tests guard that. A method of the
  `SimMediator` that only hands out the notices would be simpler.
- **Why it matters:** It is a trap for whoever adds the next request. Time is no reason: it takes about 0.1 milliseconds.
- **How sure:** Read and measured
- **How much work:** An hour

### 11. Some comments are not true

- **Where and what:**
  - `BattleScene.h` says that the class knows no event. `ShowEffect` knows three kinds of them by name, and `Follow` in `BattleCamera.cpp` two.
  - `GetThings`, see number 7
  - `helpers.rs` in `engine/tests/rules` says that two other test programs compile it. There are four.
- **Why it matters:** The first one hides something: when an event gets another name in Rust, no check on Linux notices that C++ still has the old one. A small test could compare the names, as `test_unreal.py` does with the colors.
- **How sure:** Read
- **How much work:** Minutes, and an hour with the test

### 12. A third team would hear who was shot, also out of its view

- **Where:** `as_known_to` in `senses.rs`, at `ShotFired`
- **What:** The shooter is hidden, and the target is not. With two teams, that is right, because the target is always one's own or the one that one shoots at. The scene would panic at such an event.
- **Why it matters:** Not today. But the test with three teams looks as if this were taken care of.
- **How sure:** Tried, in 40 battles with three teams: of 1,410 shots that a team was told of, 477 named somebody whom it did not see.
- **How much work:** Minutes to write it on the card for a third team. I would not build it now.

### 13. Two small ones

- `blast_of` in `choices.rs` works out twice what a throw destroys: once itself, and once inside of `danger_zone`. Read. Minutes.
- `check_a_collapse` and its neighbors in `screen.py` pick their results by place, as in `_, start, _, on_safe, _, on_nothing, ...`. Nobody can add a step without counting. Read. An hour or two, but see the next part.

## A question for the meeting

**How long will `compare.py` and `pictures.py` live?** They are about 1,200 lines, and most of them say how boxes, balls and lines look. The first real model makes a large part of them useless. So I would not clean them up now.
What stays true with any graphics is worth more care: what a click means, what the player can do, where the camera goes, and that the save is the same battle.

## What is good and has to stay

- **The scene is compared with the truth after every order, for both teams.** `truth.rs` works it out in another way. This answers my old question whether #0162 was worth it: yes, clearly.
- **`changes` compares before and after,** and nobody has to say for each kind of event what it changes.
- **`as_known_to`, `go_on`, `where_happens` and `text_for` name every kind of event** and have no `_`. Nobody can forget one.
- **The header of the Adapter is a manual that is tested.** Every example is sent, and every list in it is compared.
- **Only one file has `unsafe`,** and every line of it says why.
- **`from_both_sides` in the tests.** Each secret is checked for soldiers and for aliens.
- **A click goes the whole way in the checks of the game,** from a point in the window to the order.
- **Falling is really gone,** in both sim engines. I searched for it.

## Look here first

For the hunt (#0169). These are places that worry me, and not proofs.

1. **`compare.py` has never been seen to fail on our host.** `test_unreal.py` tests only its helpers. So put the mistakes into `BattleScene.cpp`, on Windows: a tile that keeps its old color, a wall one level too high, a label of somebody else,
   and bars for cover on the wrong side.
2. **`check_clicks_through` in `screen.py`** clicks around a ladder, a marker and a bar, and passes when nothing of them is hit. It would also pass if they were not there, or if a wall were in front of them.
3. **`check_battle` in `screen.py`** does not look at the newest line when an event has no text. A line too many there would go unnoticed.
4. **The camera asks in one way whether somebody is hidden (`IsHidden`), and the report in another one (`DescribeGoal`).** A mistake in what counts as "in the way" could be in only one of them.
5. **After an order that fails:** which buttons are there, and does aiming work? See finding 5. Nothing checks that.
6. **`printing_what_a_team_sees_gives_no_secret_of_an_enemy_away`** in `knowledge.rs` still misses the ID of a hidden shooter. I tried it again. The card is #0156.
7. **Nothing builds or checks a Shipping build.** Our options do nothing there, and there is no log. Before the first player gets one, somebody has to look at it.

The Rust side needs less. I tried mistakes in the scene (7), the Adapter (4), the `SimMediator` (1) and the sim engine (15), and only number 6 got through.

## Measured

On our XL, with 8 of its processors and the finished library. "Longest" are the two battles of `longest_battles.py`, in their last turn.

| What | An ordinary battle | The longest ones |
| --- | --- | --- |
| `scene` | 0.4 ms | 1.0 ms |
| `click` while aiming | 0.3 ms | 0.8 ms |
| `preview` | Under 0.1 ms | Under 0.1 ms |
| `changes` for 60 events | Not measured | 6.4 ms |
| `order` that ends the turn, with the bots | 0.6 ms in the middle, 4.7 at most | Not measured |

`docs/architecture.md` says up to about 15 milliseconds for each request. That may be true for the laptop, and I could not check it there.

## Where I was wrong

- **I was sure that aiming with the mouse is slow,** because every new tile makes the library go through the whole battle. It takes less than a millisecond. I would have written it down as a finding.
- **I did not believe my own numbers at first,** because they were so small. Checking the clock took a minute, and was right to do.
- **I counted wrong in between,** and said 27 of 28 mistakes. It is 26 of 27. Count first, again.

## What I have not read

- The pictures of the game on #0164 to #0167. What it looks like, I know only from the code.
- `fight_counts.py`, `rare_fights.py` and `odd_setups.py` as whole files. I read what changed in them.
- Those tests of the `SimMediator` and of the sim engine that the sprint did not change, and the map generator
- What people have said on the cards of the sprint. I read parts of the descriptions of ten of them, after the code.
- No C++ for Unreal was compiled for this, by anybody on this host.

## If you want to repeat it

The scripts were outside of the repository, and are probably gone. They were short: one asks the finished library through `ctypes`, as `test_rust_saves.py` does, and one changes a line in a copy of `engine`, runs the tests and puts it back. A copy also needs
`docs/rules.md`, because the tests of the rules read it. Without it, nothing compiles, and that looks like a mistake that was noticed.
