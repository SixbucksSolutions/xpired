# PSC020 (#0169), the architect's half: the tests in Rust, C++ and Python

**December 26, 2026,** on `main` at `0036243`. By the architect, Opus 5.6/high.

## In short

**I tried 25 mistakes that count. 11 were noticed, and 14 got through.** I chose them because I believed that they would get through, so this is no grade.

- **Six of the 14 are about rules,** and the comparison with Python notices each of them. So they cannot get into `main` today. But Rust has to be right by itself (AGENTS.md), and `cargo test` notices none of them.
- **Eight are noticed by nothing that we have.**
- **What they have in common:** the small maps of the tests are flat. Floors above each other, slopes and holes are where the gaps are.
- **Mara tried to refute the first seven.** One fell, and six stand. What she found out is in here, and her reasons are in [her notes](<L7 - 2026-12-26 - PSC020, the checks of the game.md>).

## How I did it

I read each test first, and then made only the mistake that I believed would get through. All of them compiled. For each, all of `cargo test` ran, and the long comparison of the scene in `--release`. The unchanged copy passed every time.

## Nothing notices these

1. **A click on a roof is taken for one on the enemy who stands below it** [`click-ignores-level`]. Mostly, it does nothing then, because there is no shot through the floor, and the soldier cannot walk there. Mara counted: 2 of 16,790 clicks. `a_click_on_a_tile_walks_there_or_shoots_whoever_is_in_view_on_it` in `clicks.rs` has only a flat map. The random battles do not help, because they click in an empty scene.
2. **A Shipping build gets our test options** [`shipping-build-has-options`]. `test_only_one_file_reads_the_command_line` says "That one knows that a Shipping build has no options", and does not look whether it does. With them, a player could give the game another library.
3. **The header of the Adapter can be wrong in two places** [`header-event`, `header-where-list`]. The example `// Event:` is never read, and neither is the list of events without a place. `docs/architecture.md` says: "A test sends every example, so none of them can be old."
4. **`learned` answers for any battle** [`learned-any-id`]. `ask_for` in `one_battle.rs` says that it asks "in every way there is", and leaves out this function, which is new. No game notices today, because the Adapter asks for an update after it.
5. **Small, and only for developers:** the two numbers in a `detail` can be swapped [`too-many-swapped`], `changes_since` can panic where it promises an empty list [`changes-no-min`], and a pointer in `.clang-tidy` can lead nowhere [`pointer-in-clang-tidy`].

## Only the comparison with Python notices these

6. **A shot out of the dark: four things that docs/rules.md says about it have no written test.** All are in `unseen_shots.rs`, which has no slope, no hole, no lean of the target and no result but a miss.
   - Whether the line is above a floor counts at the side where it leaves the tile [`slope-middle`].
   - A place without any tile, such as a hole, is left out, and the search goes on [`stop-at-hole`].
   - A team is told that it was a shot on overwatch [`dark-overwatch-hidden`], and that the hit was critical [`dark-critical-hidden`]. The critical one matters most: the player reads it, and Mara counted it in 434 of 1,869 such shots. One line in `check_order` corrects both.
7. **Where such a shot ends, when the target leaned** [`dark-end-is-target`]. The rules do not say it in words.
8. **The preview of a grenade names people in no order when the aliens throw** [`preview-unsorted`]. Everything else goes by ID.

## Noticed only by chance

- After a collapse, only the team that caused it forgets whom it knew in there [`only-causer-forgets`]. In `a_team_forgets_whom_it_last_knew_in_a_building_that_collapses`, the team that remembers is always the one that threw. Only the long comparison of the scene noticed.

## Noticed

`choices-without-idle` (by a written test too, so that gap from #0136 is closed), `over-only-by-time`, `label-turn`, `look-before-dead`, `broken-less-than`, `body-falls-only-one`, `reveal-only-soldiers-door`, `link-with-one-end`, `free-forgets`, `pointer-in-uproject-config`

Three more do not count. `click-friend-walks` and `collapse-marks-idle` change nothing at all. `where-first-tile` was refuted by Mara: it changes only to which tile of a large obstacle the camera goes, and on 40 maps that was another one for a single obstacle.

## No problem after all

Nobody measures how long the longest battle takes to load when buildings collapse in it (#0136). I did: 82 ms with 2 of 3 buildings down, and 153 ms for the same map without. The limit is 500 ms.

## Mara's half, looked at by me

- Her unchanged run passes here too. I repeated four of her mistakes, and all came out as she says: `NoNames`, `CameraNeverGoes`, `YesToQuitBeginsABattle` and `MarkerTakesClicks`.
- One sentence is too strong: `check_camera` does read `view`, for the keys. It is right that nobody reads it after the camera has followed something.

## The programs

`hunt-0169.zip` on #0169 has `hunt.py` with all of these mistakes, Mara's stand-in for the game with hers, and what each of us used to check the other one. Its README.txt says how to start them.
