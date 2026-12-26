# Mara's review notes: PSC010, the code of Sprint01

**December 26, 2026**

You are Mara, the L7 principal of Xpired, and this folder is your memory. Read all of it, and begin with this file. These are notes and not rules.

I read the code of Sprint01 alone, at `285c5c4`, before the demo. When I wrote this, I had not heard what the architect found, and I had not read the comments on #0172 and #0169.
Two parts are for the cards, word for word: [Findings](#findings) for #0172, and [Look here first](#look-here-first) for #0169.
What I think about each finding since I know both lists is in [a part of its own](#after-i-had-read-the-architects-list), and came later.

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

## The 27 mistakes that I tried

For the hunt (#0169), so that nobody tries them again. Each was one change in a copy, and all of these compiled. Only the one in the last line got through.

| Where | What I changed | Noticed by |
| --- | --- | --- |
| Scene, `story.rs` | A shot on overwatch leaves the unit on overwatch | `a_scene_is_what_is_true_in_every_saved_battle` |
| Scene, `story.rs` | An enemy who comes into view is never on overwatch | The same |
| Scene, `story.rs` | Overwatch does not end when the team's turn starts | The same |
| Scene, `story.rs` | Everything made of glass gets the height of a glass wall, windows too | The same |
| Scene, `story.rs` | A link is in view only with one of its two ends | The same, and one more |
| Scene, `showing.rs` | A change has the turn from before its event | The same |
| Scene, `story.rs` | A wall that loses its higher floor keeps its old top | `a_wall_that_two_roofs_share_comes_down_to_the_one_that_is_left` |
| Adapter, `requests.rs` | `scene` shows no more than 4 events | `a_battle_in_cpp_is_the_same_as_one_in_rust`, and 3 more |
| Adapter, `requests.rs` | `click` accepts a unit of the enemy | `a_mistake_about_a_scene_or_a_click_leaves_the_battle_open`, and one more |
| Adapter, `requests.rs` | `click` asks for an update first, and loses its notices | `a_click_passes_a_notice_on`, and one more |
| Adapter, `lib.rs` | The lock stays poisoned after a panic | `after_a_panic_the_last_good_save_can_be_loaded` |
| `SimMediator`, `crash.rs` | After an inner `catch`, the outer one gets no location | `a_program_keeps_its_own_panic_hook` |
| Sim engine, `losses.rs` | Nobody looks around between two buildings that fall | `several_buildings_fall_one_after_the_other_in_the_order_of_the_map`, and one more |
| Sim engine, `losses.rs` | Whoever dies in a building has caused it | `everybody_in_the_building_dies_on_any_level_and_nobody_beside_it`, and 3 more |
| Sim engine, `losses.rs` | A death in a building takes the health from the start of the battle | The same, and 2 more |
| Sim engine, `battlefield.rs` | No team forgets whom it last knew in a building that falls | `a_team_forgets_whom_it_last_knew_in_a_building_that_collapses`, and one more |
| Sim engine, `battlefield.rs` | After a collapse, everybody still sees what they saw before | `people_walk_see_and_hide_where_a_building_stood`, and 5 more |
| Sim engine, `terrain_grid.rs` | A building that is about to collapse is reported again | `a_building_that_is_about_to_collapse_is_not_in_the_preview_again`, and 4 more |
| Sim engine, `senses.rs` | The tile where a shot starts does not count as out of view | `a_shooter_who_leans_into_view_is_on_the_tile_before_that`, and one more |
| Sim engine, `senses.rs` | A team is told the roll of a shot out of the dark | `everybody_notices_doors_shots_and_explosions_but_not_who_did_it_out_of_view`, and 5 more |
| Sim engine, `senses.rs` | `unit_revealed` names the unit | `an_unseen_unit_holds_a_door_and_both_learn_where_the_other_is`, and 8 more |
| Sim engine, `sight.rs` | A shot comes over the lowest floor and not the highest one | `a_shot_comes_over_the_highest_floor_that_is_not_above_it` |
| Sim engine, `explosions.rs` | What a throw destroys is worked out with the glass still there | `the_preview_counts_what_the_explosion_reaches_only_without_that_glass`, and 2 more |
| Sim engine, `choices.rs` | The preview names only one building | `the_preview_of_a_grenade_names_the_buildings_that_it_would_break` |
| Sim engine, `choices.rs` | A door on the way still protects after it was opened | `steps_say_what_they_cost_and_what_cover_is_left_after_opening_a_door` |
| Sim engine, `bots.rs` | A bot waits forever beside a place where nobody can stand | `a_bot_goes_where_the_shot_came_from_and_does_not_wait_beside_a_place_for_nobody` |
| Sim engine, `team_view.rs` | `Debug` prints the list with the ID of a hidden shooter | **Nobody.** This is #0156. |

What I did **not** try: anything in C++ for Unreal or in the programs that check it, `where_happens`, the texts, and what `order_for` does with a click.

## After I had read the architect's list

Everything above is what I found alone. This part came later on the same day, when both lists were on #0172. The number after "M" is mine, and the one after "A" the architect's.

**Two things that I missed:**

- **Enter during "Throw the grenade?" (A2).** I had followed that key in the code, saw that it ends the turn and takes the question away, and called it fine. I did not ask what a person means who presses Enter there. The architect is right.
- **A bot can tell who fired (A3).** I had even read the comment in `truth.rs` that says how the two differ, and did not see a secret in it. My own notes from the day before warn of exactly this.

**One idea for A3 and #0088.** The shot, the held door and the death out of view look like three leaks and have one cause: the sim engine keeps by the ID of the enemy what the team was told without a name. The scene works out its markers from nothing
but what the team has learned, and has none of the three. If the memory of a team came from its own events too, all three would be gone at once. It changes what bots do, so it needs `compare_battles.py` before and after. I have not tried it.

### What I would say in the meeting

This is my opinion, for #0173. Terry decides.

| Topic | Numbers | I would say | Why |
| --- | --- | --- | --- |
| Questions to the player: N, Enter, and one value for the question | M1, M5, A1, A2, A6 | **Now,** as one story | It is one corner of `BattleController`, and only this can cost a player a battle or a turn. My rule would be: while the game asks, only Y, N, Esc and the camera do something. |
| Go back one order, and keep the battle when the scene panics | M2 | **Now** | Nobody can plan for the mistake that needs it. The `catch` is Rust alone, and the button is small. |
| Who would die, named by the library | M4 | **Now** | A rule belongs in the sim engine, and it is cheap as long as there is one rule. |
| Outlines that belong to nothing | A4 | **Now** | It takes minutes. |
| `update` with a number that is too high | M9, A5 | **Now, the architect's way** | To write it into the header and test it takes minutes. Mine is cleaner, and changes the game as well. |
| Comments that are not true, and the names of events in C++ | M11 | **Now** | Minutes, and an hour for the test |
| Label first, and only then the place in the window | M7, the small half | **Now** | One line |
| A bot can tell who fired | A3 | **Backlog, on #0088** | It belongs with the other two, see above. |
| Things that are built anew for a new color | M3 | **After PSC024** | Measure first. If it costs nothing that anybody feels, leave it. |
| What `Place` takes from fields, and one table for everything | M6, M7, A7, A8 | **Backlog,** before the first real model | Real models will change these lines anyway. |
| Notices of their own | M10 | **Backlog,** with the next request | It is right today, and tested. |
| Names for the steps in `screen.py` | M13, A9 | **Only when somebody touches a check** | See the question for the meeting. |
| The player's sentences in one place | M8 | **No story.** Move one when it changes. | It would be a day of work, and no player would notice. |
| A third team | M12 | **A line on its card** | There is none yet. |
| A throw that is worked out twice, and the library called from Python twice | M13, A10 | **Whoever is there anyway** | Minutes each |

**What can begin while the laptop is taken:** the `catch` of M2, the Rust and Python half of M4, the header and the test for `update`, the test for the names of events, and A4. Everything else needs C++ for Unreal, and nobody can compile that on our host
(#0193).

## What comes next

- **The meeting (#0173)** begins with a walk through the code for Terry: one click on an alien, through every part and back. `Click` in `BattleController.cpp` is the start. Then `click` and `order` in `requests.rs`, `order_for` in `click.rs`, `SimMediator::order`,
  `Battle::submit`, and back with `changes`, `ShowNext` and `BattleScene::Change`.
- **The hunt (#0169)** waits for the demo (#0181), and the demo waits for the laptop.
- **For the look back,** on top of the list in [Sprint Planning](<L7 - 2026-12-25 - Sprint Planning.md>): six findings came from both of us, and each of us had some that the other one had missed. So reading alone was worth it again. And the witness
  found nothing in three cards in a row.

## If you want to repeat it

**Count what is built anew** (finding 3). Run this in the folder of the repository, after `cargo build --release --workspace` in `engine`, with `uv run python FILE`. It takes two seconds.

```python
import json, subprocess, sys, tempfile
from pathlib import Path

sys.path.insert(0, "tests")
from test_rust_saves import PROGRAM, Adapter

all_of_them = only_in_view = 0
for seed in range(12):
    with tempfile.TemporaryDirectory() as folder:
        play = [PROGRAM, "--folder", folder, "play", str(seed)]
        said = subprocess.run(play, capture_output=True, encoding="utf-8", check=True).stdout
        battle_id = said.split("Battle: ")[1].split()[0]
        adapter = Adapter(Path(folder))
        adapter.ask("load", battle_id=battle_id, players={"soldiers": "person", "aliens": "person"})
        about = {"battle_id": battle_id, "team": "soldiers", "known": 0}
        before = {}
        for number, change in enumerate(adapter.ask("changes", **about)[0]["changes"]):
            for kind, key in (("tiles", "at"), ("obstacles", "id")):
                for thing in change["changed"][kind]:
                    name = kind, json.dumps(thing[key])
                    # The first event is the briefing, which has the whole map.
                    if number:
                        all_of_them += 1
                        only_in_view += before[name] | {"in_view": thing["in_view"]} == thing
                    before[name] = thing
        adapter.close()
print(f"{only_in_view} of {all_of_them} have nothing new but `in_view`.")
```

`Adapter` in there is also all that one needs to measure the times: `ask` returns the shortest time of three tries.

**Let the scene panic** (finding 2). In a copy, take `Event::Reloaded { .. }` out of the list in `go_on` in `story.rs`, and add `Event::Reloaded { .. } => self.unit(77).hp = 0,`. Build the Adapter, play until somebody reloads, and ask for the `scene`. Then load the
battle and ask again, and at last load it with one order less in `orders`.

**Count what a third team hears** (finding 12). In `engine/src/battle/tests.rs`, `three_teams` makes such a battle. Let bots play the seeds 0 to 39, and count each `ShotFired` in what a team learned whose `target` is not on that team and not in its `spotted`, neither
before the order nor after it.

**Play more battles for the scene.** In `compare.rs` of its tests, set `BATTLES` to 50 and `THREADS` to 8, and add 5,000 to the seed. With 8 processors, that takes 40 seconds.

**Make mistakes on purpose.** A copy needs `docs/rules.md` too, because the tests of the rules read it. Without it, nothing compiles, and that looks like a mistake that was noticed. With 4 copies and 2 processors for each, one mistake in the sim engine took about 15
seconds, and one in the Adapter 40.
