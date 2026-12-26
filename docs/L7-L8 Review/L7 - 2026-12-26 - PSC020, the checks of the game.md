# PSC020 (#0169), Mara's half: the programs that check the game in Unreal

**December 26, 2026,** on `main` at `0036243`. By Mara, Opus 5.6.

## In short

**I tried 51 mistakes. 16 were noticed, and 35 got through.** I chose them because I believed that they would get through, so this is no grade for the checks. It is a list of what nobody would hear about.

- **Strong:** where every tile, wall, unit and marker stands, what a click means, what the player can do, and that the save is the same battle. I hardly got anything past those.
- **Weak:** whether the player really gets to see it. The checks ask the game what it wants to show, and seldom whether it shows it.

I also looked at whether the player outside plays what it should (number 14), and changed `Styles.cpp` for real once (number 11).

## How I did it

The game cannot run here. So I wrote a stand-in for it in Python, which does with the library's answers what our C++ does. `screen.py`, `compare.py` and `player.py` run on it unchanged, with the real library, and **all checks pass on the stand-in without a mistake.** Then I put each
mistake into the stand-in. One that got through its own check had to get through all others too. For all of these, I looked at what a player would notice, and there was a difference every time.

**What this cannot say:**

- It is about the checks, and not about our C++. The stand-in is my own reading of it. The mistakes that matter most should be put into the C++ once, see [What has to wait for Windows](#what-has-to-wait-for-windows).
- **`pictures.py` did not run,** because the stand-in makes no pictures. Where I say something about it, I only read it.
- `battles.py` I only read, and found nothing worth trying.

It is in `/home/ubuntu/psc020/standin`, with every mistake by its name. The names in brackets below are those.

## The weak checks

The ones that matter most come first. "Tried" means on the stand-in.

### 1. Nothing checks that the mouse works

- **Promise:** `docs/architecture.md`: "A click takes the same way as one with a mouse"
- **Gets through:** The left button of the mouse is not bound at all, or `GetMousePosition` gives another point. The same for aiming with the mouse. `BattleChecker` calls `Click` and `Aim` by itself, and turns the aiming of the mouse off.
- **How sure:** Read. The stand-in has no mouse.

### 2. `check_texts` in `compare.py`

- **Promise:** "Check that what the game wants to say is drawn too"
- **Gets through:** It looks only at the news and at what the soldier has left. So all of these are missing in the window, and nobody notices: the names above everybody, with the chance to hit [`NoNames`], everything that has happened [`NoLog`], whose turn it is
  [`NoTurn`], and the keys of the camera [`NoHelp`]. Names can also stand at the left side and not above anybody [`NamesElsewhere`], and the log can keep a single line [`OnlyTheLastLine`].
- **How sure:** Tried, all six
- **Why:** A label that is not in the window is excused, because there may be no room for it. With no label at all, everything is excused.

### 3. `expect_to_see` in `screen.py`, and with it every check of the camera

- **Promise:** "The camera shows what happens after each of 33 orders"
- **Gets through:**
  - The camera knows where to go, and never moves [`CameraNeverGoes`]. The checks compare where it wants to go. Where it is, is in the report as `view`, and nobody reads that.
  - A door, a crate or the tile of a shot is hidden behind a wall [`WallsHideOnlyPeople`]. Only units are looked at. This changed the view in 249 of 1,827 moments.
  - When an enemy comes into view, whoever sees them is not in the picture [`ForgetsWhoSeesThem`].
  - The camera turns 340 degrees for 20 [`TurnsTheLongWay`].
  - It leaves the place to which the player has just zoomed with the wheel [`FollowsInTheHand`]. Only the key D is tried.
- **How sure:** Tried, all five

### 4. `check_what_does_not_work` in `screen.py`

- **Promise:** "What does not work is told to the player, and nothing is lost before they agree"
- **Gets through:** "Yes" is tried only for a new battle. Whoever wants to quit and says yes can get a new battle [`YesToQuitBeginsABattle`], and so can whoever wanted to load a save [`YesToLoadBeginsABattle`]. And the text that the battle could not be saved can stay
  forever, although it was saved long ago [`WarningStaysForever`].
- **How sure:** Tried, all three

### 5. `check_the_start` in `screen.py`

- **Promise:** "The game starts with the last battle, or with a new one when there is none"
- **Gets through:** The newest save looks fine in the list and is damaged. Then the window stays empty, without any battle [`DamagedSaveLeavesNothing`]. Our C++ does it right, and an old save is checked, but not a damaged one.
- **How sure:** Tried

### 6. `check_a_collapse` in `screen.py`

- **Promise:** The player sees what the question is about, and a click hits what it seems to
- **Gets through:**
  - While the game asks, the mouse still aims, and the preview shows another tile than the one that the grenade would fly to [`YesThrowsWhereTheMouseIs`].
  - The stripes on a building that is about to collapse take every click, so nobody can walk out of it with a click [`WarningTakesClicks`]. No check ever clicks on a tile there.
  - The bars around such a building take clicks too [`BarsTakeClicks`]. In C++, only the order of the calls prevents that today (finding 6 on #0172).
- **How sure:** Tried, all three

### 7. `check_clicks` in `screen.py`: skipping, and a chosen soldier who dies

- **Gets through:** "Skip to the end" does nothing [`SkipDoesNothing`], or is not there at all [`SkipIsNeverOffered`]. The report shows the rest of the events by itself, so nobody notices. When the chosen soldier dies, nobody else is chosen [`TheDeadStayChosen`].
- **How sure:** Tried, all three

### 8. `check_battle` in `screen.py`

- **Promise:** The player reads the text of each event
- **Gets through:** An event without a text writes something into the log all the same [`ALineTooMany`].
- **How sure:** Tried

### 9. `check_camera` in `screen.py`

- **Promise:** "The keys of the camera move it where they should"
- **Gets through:** W, A, S and D ignore where the camera looks [`ForwardIsAlwaysEast`]. The check looks to the east each time, and there it is the same.
- **How sure:** Tried

### 10. `check_signs`, `check_effect`, `check_frames` and `check_cover` in `compare.py`

- **Promise:** What stands on the screen is what should be there
- **Gets through:**
  - The ring is under another soldier than the chosen one [`RingUnderSomebodyElse`].
  - Whether something can be seen is asked only for things. So the line of a shot and the flash of a grenade [`Invisible_effects`], what a grenade would do [`Invisible_blast`] and the bars for cover [`Invisible_cover`] can all be invisible. The frames for a walk
    and the ring can be too [`Invisible_steps`, `Invisible_ring`], but `pictures.py` would notice these two.
- **How sure:** Tried, all six. What `pictures.py` would do is read.

### 11. `check_obstacle`, `check_unit` and `check_tile` in `compare.py`

- **Promise:** The game shows what is there
- **Gets through:** This is about looks, and goes away with the first real model.
  - A wire fence and the upper half of a window are solid boards [`FencesAreWalls`].
  - Soldiers have the shape of aliens [`SoldiersLookLikeAliens`], although `docs/colors.md` says that nobody may need a color to tell them apart.
  - Grass is blue [`GrassIsWater`], and doors have the color of walls [`DoorsLookLikeWalls`]. I also gave grass the color of water in `Styles.cpp` itself, and all of `test_unreal.py` passed.
  - The colors of the two teams are swapped [`ColorsOfTheTeamsAreSwapped`]. `pictures.py` would notice this one.
- **How sure:** Tried, all five. What `pictures.py` would do is read.

### 12. `check_the_floors` in `screen.py`

- **Promise:** There is time to read what happens
- **Gets through:** Only shots stay long enough, and everything else rushes by [`TooQuickToRead`]. This is far-fetched, and I would not correct it.
- **How sure:** Tried

### 13. `check_a_shot_from_the_dark` in `screen.py`

- **Promise:** It looks at three such shots.
- **Gets through:** It passes with a single one, and only says so. Run alone, that is just what it does.
- **How sure:** Tried

### 14. `player.py` never has to do anything

- **Promise:** `docs/architecture.md`: the player outside clicks "on slopes, upper floors and doors too"
- **Gets through:** How often it clicked on what is printed, and compared with nothing. I made it stop clicking on doors, on slopes and upstairs, and in the end on anything but its own soldiers. `check_clicks` passed each time. The comparison of the scene in Rust has a least number for
  each of these, and that is the model.
- **How sure:** Tried

## What was noticed

A click that hits a ladder, stairs, a marker, a bar for cover, a body or a pole. Aiming that ends after "No". A preview that does not name the thrower. Tab that goes to the wrong soldier. Another soldier who is chosen after each order. A camera that is content with somebody at the edge
of the picture. A start that says nothing about an old save. A tile that keeps its old color, a wall one storey too high, the name of somebody else, and cover on the wrong side.

**Two of my own guesses on #0169 were wrong.** `check_clicks_through` does notice a marker and a bar that take clicks. And the four mistakes that I had asked for in `BattleScene.cpp` are noticed.

## Two checks that hold on to what we may want to change

Whoever corrects the first two findings of the architect's list on #0172 has to change these checks, or the build fails:

- `check_aim` wants Enter and Tab to work during "Throw the grenade?", and `check_what_does_not_work` wants Enter to go on during the question about saving.
- `check_new_battle` and `check_what_does_not_work` want N to begin a new battle at once.

I tried both corrections on the stand-in, and these checks refused them.

## What has to wait for Windows

To be sure that the stand-in did not fool me, put these into the C++, one at a time, and run `unreal/screen.py`. The first five are enough:

1. In `BattleCamera::Tick`, take out `Place()` at the end of the glide.
2. In `BattleHud::DrawHUD`, take out `WriteLabels`.
3. In `SetupInputComponent`, take out the line with `EKeys::LeftMouseButton`.
4. In `ABattleController::Close`, set `Again` to `NewBattle` and not to `Quit`.
5. In `Styles.cpp`, give grass the color of water.
6. In `ShowPreview` of `BattleScene.cpp`, set `bCanBeClicked` to true first.
7. In `PlaceSigns`, put the ring under the first soldier.

Everything about pictures has to wait too: what `check_picture` promises, I have not tried at all.

**Correcting the checks does not have to wait.** All of it is in Python, and the stand-in shows at once whether the corrected check notices the mistake, and still passes without it.

## What I would correct

For the cleanup (#0171), if Terry wants it: numbers 1 to 9 and 14. Most are a few lines each. For 2, 3, 8 and 10, the report already has what is needed. For 1, the check has to send real clicks, and that is some work on Windows. I would leave 11 and 12 alone, because of the boxes.

---

# Part 2: Mara tries to refute the architect's seven

**December 26, 2026.** In a copy of my own, at `0036243`. "Python" is `tests/compare_fights.py --short`, as `check.py` runs it. The fingerprints and `compare_engines.py` noticed none of them.

**One is refuted (3), and six survive.** Of those, two are weak tests (2, 4), and four are gaps, because no test promises them (1, 5, 6, 7). `docs/architecture.md` says that `cargo test` has to notice a broken rule alone, so 4 to 7 count although Python notices them.

| Mistake | Verdict | Would somebody notice? | Does another check? | Is there a test that promises it? |
| --- | --- | --- | --- | --- |
| 1. `header-event` | **Survives, as a gap** | Whoever writes a game and copies the example | No | None. `examples.rs` promises requests, orders, problems and the six kinds of things. But `docs/architecture.md` says that a test sends **every** example, and that sentence is not true. |
| 2. `click-ignores-level` | **Survives, as a weak test** | Yes, and seldom: 2 of 16,790 clicks in 12 battles of bots | No. The checks of the game pass too, on my stand-in. | `a_click_on_a_tile_walks_there_or_shoots_whoever_is_in_view_on_it` says "on it" |
| 3. `where-first-tile` | **Refuted** | No. In 12 battles, no place was another one. On 40 maps, 14 obstacles are on several tiles, and for only one of them the middle is not the first tile. | No | `an_obstacle_is_on_a_tile_that_is_there` still keeps its promise: the first tile is there too. The header promises no more than "the place to look at". |
| 4. `slope-middle` | **Survives, as a weak test** | Hardly ever: in none of 300 battles of bots | Python, in one battle on one of our own maps. There, the team is told a tile that is 5 away from the right one. | `a_shot_comes_over_the_highest_floor_that_is_not_above_it` promises just that, and has no slope |
| 5. `stop-at-hole` | **Survives, as a small gap** | No player: none of 300 maps has a hole in the ground | Python, on a small random map | None. The rule and the comment of `tiles_below` say it. |
| 6. `dark-overwatch-hidden` | **Survives, as a gap** | Not today: the text for a shot out of the dark leaves out overwatch on purpose. It was so for 194 of 1,869 such shots. | Python | None. `no_team_ever_learns_the_tile_of_an_unseen_shooter_unless_the_rule_says_so` sees such shots and skips this field. |
| 7. `dark-critical-hidden` | **Survives, as a gap, and matters most of the four** | Yes: the player reads "hits" and not "hits critically", for 434 of 1,869 such shots | Python, at once | None. `texts.rs` has the text, with a made-up event. The test from number 6 skips this field too. |

## What to add

- **2:** The click does not shoot the enemy below, as the list says. It means **nothing**, because that soldier has no shot through the floor. So the player cannot walk to a tile on the roof that is right above an alien in view. I tried it with the hut of
  `saves_to_show.py`: the click gives a walk without the mistake, and `null` with it.
- **3:** Then `middle_of(tiles)` in `tile_at` is more than anybody needs. I would write no test for it, and take the first tile, or leave it as it is.
- **6 and 7:** One line corrects both: compare `reaction` and `result` with the real shot, right where `check_order` in `unseen_shots.rs` looks at `chance`, `cover`, `flanked` and `roll`.

## Two of the second round, which nobody asked me about

I only read these. They change nothing, so I would not count them:

- `collapse-marks-idle`: `check_the_rest` in `terrain_grid.rs` refuses a building that needs more supports than it has. So the smaller one of the two numbers is always `needs`.
- `click-friend-walks`: whoever is drawn on a tile is in `occupied` too, so no step leads there. `walk` finds nothing, and the answer is `null`, as before.

## How

The programs are in `/home/ubuntu/psc020/refute`: `others.py` asks the other checks, and `felt.py`, `told.py` and `hut2.py` count and show. My first count for number 2 found nothing, because I had left out soldiers who cannot shoot. Those are the ones that matter there.
