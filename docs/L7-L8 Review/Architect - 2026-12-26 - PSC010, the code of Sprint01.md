# The architect's notes: PSC010, the code of Sprint01

**December 26, 2026**

These are notes and not rules. The architect (Opus 5.6/high) read the code of Sprint01 alone, at `285c5c4`, before the demo. [Mara's notes](<L7 - 2026-12-26 - PSC010, the code of Sprint01.md>) have her half.
Both lists are on #0172 too, and both hints for the hunt are on #0169.

"Tried" means seen in a test or by running it. "Read" means only read. Nothing of Unreal was built or run for this.

## For the meeting

The meeting with Terry is #0173. Each finding is for now, for Backlog or for never.

**Both found these six, each alone.** The first number is Mara's, and the second one the architect's.

| Finding | Mara | Architect |
| --- | --- | --- |
| N begins a new battle at once, and no key leads back to the old one | 1 | 1 |
| One question to the player is spread over several variables | 5 | 6 |
| Drawing depends on what was drawn before | 6 | 7 |
| All things are in one table, with a text as the key | 7 | 8 |
| `update` accepts a `known` that is too high, and the game relies on it | 9 | 5 |
| `screen.py` matches results by their place | 13 | 9 |

**What the architect would do,** said after reading both lists:

- **Now:** N and Enter together with the question in one struct, because all of them are in the same corner (Mara's 1 and 5, the architect's 1, 2 and 6). Then a way back by one order (Mara's 2), and the outlines in `compare.py` (4).
- **On a card that is there already:** the bot that can tell who fired belongs to #0088, beside the death out of view (#0110).
- **After measuring:** what is built anew when only its view changes (Mara's 3). PSC024 (#0188) comes first.
- **One question only for Terry:** what should Enter do while the game asks something?

## Findings

**1. The key N leaves a battle without asking, and no key leads back to it.**

- Where: `AllButtons`, `NewBattle` and `FindLastSave` in unreal/Source/Xpired/BattleController.cpp.
- What: N means "No" while the game asks, and "New battle" as soon as it does not. Nobody is asked before a new battle. She saves it at once, so it is the newest save, and L and the start of the game only ever take the newest one.
- Why it matters: whoever answers a question with N and hits it twice is in another battle. The old one is on the disk, and a player cannot get to it. #0194 has a list of saves as a wish, but not this.
- How sure: the part about the saves is tried, through the library. The keys are read.
- Work: an hour to ask first or to take another key. A list of saves is a story.

**2. While the game asks "Throw the grenade?", Enter ends the turn.**

- Where: `CanCommand` and `GiveOrder` in BattleController.cpp.
- What: `CanCommand` does not ask whether there is a question, so Enter still works, and the question goes away.
- Why it matters: Enter is what many people press to say yes. They lose the throw and the rest of the turn. For the question about a battle that is not saved, `check_what_does_not_work` in screen.py expects that Enter goes on. So this is for Terry: what should Enter do while the game asks?
- How sure: read. No check presses Enter during the question about a grenade.
- Work: minutes, and a check in screen.py.

**3. A bot can tell which enemy fired from the dark.**

- Where: `give_away` in engine/src/battle/senses.rs, and `_reveal` in src/xpired/battle.py.
- What: a team remembers an enemy on one tile. When that enemy fires unseen, the tile of the shot takes the place of the old one. When another enemy fires, the old one stays. The team is told the same both times, and `TeamView::last_known` differs. A person keeps the old marker both times.
- Why it matters: AGENTS.md says that a bot MUST use only what its team knows. Both sim engines do the same, so the witness cannot find it.
- How sure: tried. [The test](#the-test-for-finding-3) is below.
- Already known: the same for a death out of view (#0110, decided, and the work is on #0088). That one is still so today, tried too. The shot is not on #0088, and belongs there.
- Work: a part of #0088. It changes new battles, in both languages.

**4. compare.py does not notice an outline that belongs to nothing.**

- Where: `compare` in unreal/compare.py.
- What: outlines go into a dictionary of their own, and nobody asks in the end whether one is left. For other pieces, somebody does. Outlines around obstacles are never looked at either.
- Why it matters: a line around somebody who is gone could stay on the map, and every check would pass.
- How sure: tried. A stray outline passes, and a stray piece fails.
- Work: minutes, and then one build on Windows.

**5. `update` accepts a `known` that is too high, and the game relies on it.**

- Where: `learned_since` in engine/mediator/src/open_battle.rs, and `Begin` with `Beyond` in BattleController.cpp.
- What: `update` answers with an empty list, while `scene` and `changes` say `mistake`. The game sends 1,000,000,000 on purpose, to get only the choices. The header does not say that this is allowed.
- Why it matters: whoever makes the three the same breaks the start of the game, and only a build on Windows shows it. Another game with an old number after `load` with `orders` hears nothing of its mistake.
- How sure: tried.
- Work: minutes. Say it in the header, and test it.

**6. One question to the player is spread over four fields.**

- Where: `Question`, `Dangerous`, `Again` and `Warning` in BattleController.
- What: which question it is follows from which of the texts are empty. `GiveOrder` clears `Question` and not `Dangerous`. When the order for a throw fails, for example after a crash, "Throw it" is still offered without a question.
- Why it matters: every new question needs care in about six functions. Findings 1 and 2 come from the same corner.
- How sure: read.
- Work: an hour or two for one struct with the text, what yes does, and what no does.

**7. In BattleScene, the arguments of `Place` hide in fields.**

- Where: `Current`, `CurrentList`, `CurrentKey`, `CurrentLevel` and `bCanBeClicked` in BattleScene.cpp.
- What: `ShowChoices` and `ShowPreview` never set `bCanBeClicked`. It is right only because `PlaceSigns` or `ShowEffect` ran before and left it at false.
- Why it matters: after a change of the order, frames and bars could swallow clicks, far away from the line that somebody changed.
- How sure: read.
- Work: an hour or two.

**8. A thing on the screen does not know which one it is.**

- Where: `FThing` in BattleScene.h.
- What: the text "units " is put together or taken apart in nine places, in five files. "soldiers" stands in three files, and `PutUnit` finds out who is a soldier by comparing colors.
- Why it matters: a third team or another list means a search through text.
- How sure: read, and counted.
- Work: an hour.

**9. screen.py is hard to change.**

- What: steps and results belong together by their place, as in `_, start, _, on_safe, _, on_nothing, ...` and `done[-4]`. Load, update and scene are written out in about ten checks. The first mistake ends everything, so a run of some minutes shows one mistake.
- Why it matters: one more step in the middle shifts all others, and a shifted one can still pass.
- How sure: read.
- Work: half a day. Names for steps bring the most.

**10. The library is called from Python twice.**

- Where: `Outside` in unreal/outside.py, and `Adapter` in tests/test_rust_saves.py.
- Why it matters: small. Whoever changes one of the four functions has to find both.
- How sure: read. Work: minutes.

## What is good and has to stay

- No `_` for events: `as_known_to`, `go_on`, `text_for` and `where_happens` all name every kind. So a new event does not compile before somebody has decided.
- The scene is compared before and after each event, and remembers nothing.
- The header is a test: every example in it is sent, and its lists are compared with what Rust knows.
- All `unsafe` is in one file, with four functions, and each says what it relies on.
- `Describe` asks Unreal what stands there, and a program outside works out what should. player.py plays whole battles with clicks.
- truth.rs works out the scene from the battle, in another way than the code. Its counts prove that rare things came up.
- The preview of a throw is checked against the throw itself.

## What nobody found out

- Why the game once ended with 777003 while it was closing (#0181). I read the order in which things close, and saw no reason.
- Whether anything of this looks right in the picture.

## Look here first

- compare.py: leftover outlines (finding 4), and `check_signs` accepts no ring at all. Only the picture "aim" would notice that nobody is marked.
- BattleController while a question is on the screen: every key, not only Y, N and Esc.
- secrets.rs: `ask_everything` is the right tool, and is used for a collapse. Use it for a shot out of the dark, a death out of view and a held door too.
- `test_a_game_is_over_when_the_last_alien_dies_in_its_own_turn` went with games.py. By its name, I found no such test for the `SimMediator`.
- screen.py: move one step, and see whether its check notices.

## The test for finding 3

It goes at the end of `secrets.rs` in `engine/tests/rules`. It fails today, because the team is told the same in both battles, and a bot gets different tiles.

```rust
#[test]
fn trial_a_shot_out_of_the_dark_does_not_say_whose_it_was() {
    let mut units = vec![soldier(1, at(0, 0)), soldier(3, at(6, 3)), alien(9, at(6, 0)), alien(8, at(8, 0))];
    for unit in &mut units {
        unit.sight = if unit.id < 8 { 3 } else { 20 };
    }
    let play = |shooter: u32| {
        let mut fight = Fight::new(field(15, 7, vec![]), units.clone(), &[100]);
        fight.walk(3, &[at(6, 4), at(6, 5), at(6, 6)]);
        assert_eq!(fight.0.known(TeamId::Soldiers).last_known().get(&9), Some(&at(6, 0)));
        fight.end_turn();
        fight.shoot(shooter, 1);
        fight.end_turn();
        fight
    };
    let (known_one, other) = (play(9), play(8));
    assert_eq!(known_one.learned_by(TeamId::Soldiers), other.learned_by(TeamId::Soldiers), "SAME NEWS");
    let known = |fight: &Fight| fight.0.view(TeamId::Soldiers).last_known().clone();
    assert_eq!(known(&known_one), known(&other), "A BOT CAN TELL");
}
```

## Where I was wrong

- **I took something for new that Terry had decided already.** That a bot learns of a death out of view is #0110, and the work is on #0088. Look on the board before you write a finding down.
- **I noted that a preview works out twice what breaks, and measured it afterward.** The slowest of 896 previews took 0.05 milliseconds. So it is no matter of speed.

## If you want to repeat it

- The stray outline: call `compare` in `compare.py` with an empty scene and one piece, once with `is_outline` and once without. Only the second one fails.
- The high `known` and the newest save: ask the finished library through `ctypes`, as `test_rust_saves.py` does.
