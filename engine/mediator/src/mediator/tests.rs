//! What happens when the sim engine panics. These tests take its dice away for that.

#![expect(
    clippy::panic_in_result_fn,
    reason = "A test has to stop when something is wrong"
)]

use std::error::Error;
use std::fs;

use uuid::Uuid;
use xpired_engine::battle::Battle;
use xpired_engine::events::{BattleSetup, Order, TeamId};

use self::engine_helpers::{alien, at, field, setup, soldier};
use self::folder::Folder;
use crate::checksum::Checksum;
use crate::crash::catch;
use crate::log::{Belonging, Entry, do_they_belong};
use crate::open_battle::{Candidate, now};
use crate::players::{Player, Players, only_bots, person_against_bot};
use crate::problem::{Problem, ProblemKind};
use crate::replay::{Failure, Progress};

use super::SimMediator;

// Both files belong to other test programs, and nothing can be imported from those. `#[path]`
// compiles them here once more. `tests/battles/main.rs` does the same.
#[expect(dead_code, reason = "The tests of the sim engine use the rest")]
#[path = "../../../tests/rules/helpers.rs"]
mod engine_helpers;
#[path = "../../tests/battles/folder.rs"]
mod folder;

type Tested = Result<(), Box<dyn Error>>;

const SOLDIERS: TeamId = TeamId::Soldiers;
const SHOT: Order = Order::Shoot { unit: 1, target: 2 };

/// Two people who see each other from the start. Only shots roll any dice, also those on overwatch.
fn duel() -> BattleSetup {
    let units = vec![soldier(1, at(0, 0)), alien(2, at(7, 0))];
    let mut duel = setup(field(8, 1, vec![]), units);
    duel.max_turns = 50;
    duel
}

fn two_people() -> Players {
    [SOLDIERS, TeamId::Aliens]
        .map(|team| (team, Player::Person))
        .into()
}

/// Make the next roll panic. The battle is replaced by the same one with loaded dice, and there is
/// no roll left on them. This is how a test gets a mistake in the sim engine without making one.
fn take_dice_away(mediator: &mut SimMediator) {
    if let Some(open) = &mut mediator.open_battle {
        open.take_dice_away();
    }
}

fn log_of(folder: &Folder, id: Uuid) -> Result<Vec<Entry>, Box<dyn Error>> {
    let log = fs::read_to_string(folder.file(id, "log.jsonl"))?;
    let entries = log.lines().map(serde_json::from_str);
    Ok(entries.collect::<Result<_, _>>()?)
}

fn kind_of<Answer>(answer: Result<Answer, Problem>) -> Option<ProblemKind> {
    answer.err().map(|problem| problem.kind)
}

#[test]
fn a_panic_ends_the_battle_until_somebody_loads_it() -> Tested {
    let folder = Folder::new();
    let mut mediator = SimMediator::new(folder.path(), "Test");
    let id = mediator.start_from(duel(), two_people())?.battle_id;
    let step = Order::Move {
        unit: 1,
        path: vec![at(1, 0)],
    };
    mediator.order(id, SOLDIERS, step)?;
    let safe = fs::read(folder.file(id, "save.jsonl"))?;
    take_dice_away(&mut mediator);
    let before = now();
    let problem = mediator.order(id, SOLDIERS, SHOT).err();
    let problem = problem.ok_or("The shot needs a die.")?;
    assert_eq!(problem.kind, ProblemKind::Crash);
    assert!(problem.message.contains("Everything before it is safe"));

    // The order was in the log before it was carried out, and nothing comes after the crash.
    let log = log_of(&folder, id)?;
    let Some(
        [
            ..,
            Entry::Order {
                number: 2, order, ..
            },
            Entry::Crashed {
                message,
                at: time,
                location: Some(location),
            },
        ],
    ) = log.get(..)
    else {
        return Err(format!("{log:?}").into());
    };
    assert_eq!(order, &SHOT);
    assert_eq!(problem.detail.as_ref(), Some(message));
    assert!((before..=now()).contains(time));
    assert!(message.starts_with("A roll from"), "{message}");
    // The panic was where the dice are, and the way there went through the function for a shot.
    assert!(location.file.ends_with("seeded_random.rs"), "{location:?}");
    assert!(location.line > 0);
    for name in ["submit", "actions.rs:", "open_battle.rs:"] {
        assert!(location.backtrace.contains(name), "{name}: {location:?}");
    }

    // She loads nothing by herself.
    let gone = Some(ProblemKind::NotOpen);
    assert_eq!(kind_of(mediator.order(id, SOLDIERS, SHOT)), gone);
    assert_eq!(kind_of(mediator.update(id, SOLDIERS, 0)), gone);
    assert_eq!(kind_of(mediator.preview(id, SOLDIERS, 1, at(3, 0))), gone);
    assert_eq!(fs::read(folder.file(id, "save.jsonl"))?, safe);

    // The battle in the save has its dice.
    mediator.load(id, two_people(), None)?;
    mediator.order(id, SOLDIERS, SHOT)?;
    assert_eq!(mediator.check(id)?.orders, 2);
    Ok(())
}

#[test]
fn a_crash_while_loading_has_its_location_only_in_the_log() -> Tested {
    let folder = Folder::new();
    let mediator = &mut SimMediator::new(folder.path(), "Test");
    let id = mediator.start_from(duel(), two_people())?.battle_id;
    // No save is known that makes the sim engine panic when it plays the battle again. So this
    // begins where `replay` would have caught it.
    let crash = catch(|| {
        let battle = Battle::with_rolls(duel(), Vec::new());
        battle.map(|(mut battle, _)| battle.submit(SHOT))
    });
    let failure = Failure::from(crash.err().ok_or("The shot needs a die.")?);
    let expected = failure.location.clone();
    assert!(expected.is_some());
    let problem = mediator.log_failure(id, failure);
    assert_eq!(problem.kind, ProblemKind::Crash);
    assert!(
        !format!("{problem:?}").contains("seeded_random.rs"),
        "{problem:?}"
    );
    let log = log_of(&folder, id)?;
    let Some(Entry::Failed { location, .. }) = log.last() else {
        return Err(format!("{log:?}").into());
    };
    assert_eq!(location, &expected);
    Ok(())
}

#[test]
fn a_panic_of_a_bot_leaves_a_save_in_which_the_person_decides() -> Tested {
    let folder = Folder::new();
    let mut mediator = SimMediator::new(folder.path(), "Test");
    let id = mediator.start_from(duel(), person_against_bot())?.battle_id;
    let watch = Order::Overwatch { unit: 1 };
    mediator.order(id, SOLDIERS, watch)?;
    take_dice_away(&mut mediator);
    let ended = mediator.order(id, SOLDIERS, Order::EndTurn {});
    assert_eq!(kind_of(ended), Some(ProblemKind::Crash));
    let log = log_of(&folder, id)?;
    let Some([.., given, Entry::Crashed { .. }]) = log.get(..) else {
        return Err(format!("{log:?}").into());
    };
    assert!(matches!(
        given,
        Entry::Order {
            team: TeamId::Aliens,
            why: Some(_),
            ..
        }
    ));

    mediator.load(id, person_against_bot(), None)?;
    assert_eq!(mediator.check(id)?.orders, 1);
    mediator.order(id, SOLDIERS, Order::EndTurn {})?;
    assert!(mediator.check(id)?.orders > 2);
    Ok(())
}

/// The new battle has the slot before its bots play. So the old one is closed whatever they do, and its
/// save has everything.
#[test]
fn a_bot_that_crashes_a_new_battle_leaves_none_open() -> Tested {
    let folder = Folder::new();
    let mut mediator = SimMediator::new(folder.path(), "Test");
    let old = mediator.start_from(duel(), two_people())?.battle_id;
    let bots = mediator.start_from(duel(), only_bots())?.battle_id;
    let read = |id, name| fs::read(folder.file(id, name));
    let orders = mediator.check(bots)?.orders;
    let crash = Some(ProblemKind::Crash);
    let gone = Some(ProblemKind::NotOpen);

    for (is_loaded, team) in [(true, SOLDIERS), (false, TeamId::Aliens)] {
        mediator.load(old, two_people(), None)?;
        mediator.order(old, team, Order::EndTurn {})?;
        let files = (read(old, "save.jsonl")?, read(old, "log.jsonl")?);
        // The first bot shoots, and there is no roll for that.
        let (battle, start) = Battle::with_rolls(duel(), Vec::new())?;
        let mut progress = Progress::default();
        progress.add(start)?;
        let candidate = Candidate::new(battle, progress);
        let crashed = if is_loaded {
            mediator.go_on(bots, candidate, only_bots())
        } else {
            mediator.begin(candidate, only_bots())
        };
        assert_eq!(kind_of(crashed), crash);
        assert_eq!(kind_of(mediator.update(old, SOLDIERS, 0)), gone);
        assert_eq!(kind_of(mediator.close(bots)), gone);
        assert_eq!((read(old, "save.jsonl")?, read(old, "log.jsonl")?), files);
    }
    let last = log_of(&folder, bots)?.pop();
    assert!(matches!(last, Some(Entry::Crashed { .. })), "{last:?}");
    // The one from a save has it still. The one that has just begun is saved as it was at its start.
    assert_eq!(mediator.check(bots)?.orders, orders);
    let saves = mediator.saves()?;
    assert_eq!(saves.len(), 3);
    let begun = saves
        .iter()
        .find(|save| ![old, bots].contains(&save.battle_id));
    let begun = begun.ok_or("The new battle has no save.")?.battle_id;
    assert_eq!(mediator.check(begun)?.orders, 0);
    assert!(mediator.load(begun, only_bots(), None)?.is_over);
    Ok(())
}

#[test]
fn a_crash_after_a_failed_save_does_not_promise_too_much() -> Tested {
    let folder = Folder::new();
    let mut mediator = SimMediator::new(folder.path(), "Test");
    let id = mediator.start_from(duel(), two_people())?.battle_id;
    // She writes a save to `save.tmp` first. A folder with that name makes it fail.
    fs::create_dir_all(folder.file(id, "save.tmp"))?;
    let update = mediator.order(id, SOLDIERS, Order::Overwatch { unit: 1 })?;
    assert_eq!(update.notices.len(), 1);
    // Somebody on overwatch needs a die for whoever moves in view.
    mediator.order(id, SOLDIERS, Order::EndTurn {})?;
    take_dice_away(&mut mediator);
    let step = Order::Move {
        unit: 2,
        path: vec![at(6, 0)],
    };
    let problem = mediator.order(id, TeamId::Aliens, step).err();
    let message = problem.map_or_default(|problem| problem.message);
    assert!(
        message.contains("only what an older save has is safe"),
        "{message}"
    );
    // What was not saved is gone, and nobody can keep it by refusing. So there is nothing to ask.
    fs::remove_dir(folder.file(id, "save.tmp"))?;
    mediator.load(id, two_people(), None)?;
    Ok(())
}

/// Give the orders with these numbers, none of which rolls any dice. In each turn, somebody takes a
/// step, goes back and ends the turn. So 6 orders are a turn of both teams, and the number alone
/// says what comes next.
fn walk(mediator: &mut SimMediator, id: Uuid, from: usize, to: usize) -> Tested {
    for number in from..to {
        let (team, unit, there, back) = if number % 6 < 3 {
            (SOLDIERS, 1, at(1, 0), at(0, 0))
        } else {
            (TeamId::Aliens, 2, at(6, 0), at(7, 0))
        };
        let path = |tile| Order::Move {
            unit,
            path: vec![tile],
        };
        let order = match number % 3 {
            0 => path(there),
            1 => path(back),
            _ => Order::EndTurn {},
        };
        mediator.order(id, team, order)?;
    }
    Ok(())
}

/// A log goes on when somebody goes back to an earlier order, and so it can belong to several
/// saves. This plays the example on the poster "What lives around a save".
#[test]
fn saves_and_logs_belong_together_after_going_back_and_after_a_crash() -> Tested {
    //   orders 1 to 30 -- 31 to 40 -- 41 to 50     `old_40` and `with_50`
    //                  \- 31 to 40, other ones     `with_40`, and then a crash
    //
    // The log has all of these orders, so it belongs to all three saves.
    let folder = Folder::new();
    let mut mediator = SimMediator::new(folder.path(), "Test");
    let read = |id, name| fs::read(folder.file(id, name));
    let id = mediator.start_from(duel(), two_people())?.battle_id;
    // An order that was refused is in the log too, but it is not one of the 50.
    let refused = mediator.order(id, SOLDIERS, Order::Reload { unit: 1 });
    assert_eq!(kind_of(refused), Some(ProblemKind::Refused));
    walk(&mut mediator, id, 0, 40)?;
    let old_40 = read(id, "save.jsonl")?;
    walk(&mut mediator, id, 40, 50)?;
    let with_50 = read(id, "save.jsonl")?;

    assert_eq!(mediator.load(id, two_people(), Some(30))?.battle_id, id);
    assert_eq!(read(id, "save.jsonl")?, with_50);
    // Other orders than before: both teams only end their turns.
    for team in [SOLDIERS, TeamId::Aliens].into_iter().cycle().take(10) {
        mediator.order(id, team, Order::EndTurn {})?;
    }
    let with_40 = read(id, "save.jsonl")?;
    take_dice_away(&mut mediator);
    let crash = mediator.order(id, SOLDIERS, SHOT);
    assert_eq!(kind_of(crash), Some(ProblemKind::Crash));
    let log = read(id, "log.jsonl")?;
    assert_eq!(read(id, "save.jsonl")?, with_40);
    for save in [&old_40, &with_50, &with_40] {
        assert_eq!(do_they_belong(save, &log)?, Belonging::Yes);
    }

    // Another battle from the same setup, with none of the orders or with others.
    let other = mediator.start_from(duel(), two_people())?.battle_id;
    let nothing = read(other, "save.jsonl")?;
    mediator.order(other, SOLDIERS, Order::Overwatch { unit: 1 })?;
    for save in [nothing, read(other, "save.jsonl")?] {
        assert_eq!(do_they_belong(&save, &log)?, Belonging::No);
    }
    // A log with the same ID and orders is still about another battle when the setup is different.
    let mut lines = str::from_utf8(&log)?.lines().map(str::to_owned);
    let mut first: Entry = serde_json::from_str(&lines.next().ok_or("The log is empty.")?)?;
    if let Entry::Battle { setup_checksum, .. } = &mut first {
        *setup_checksum = Checksum::of(b"");
    }
    let changed = [serde_json::to_string(&first)?].into_iter().chain(lines);
    let changed = changed.collect::<Vec<_>>().join("\n");
    assert_eq!(do_they_belong(&with_40, changed.as_bytes())?, Belonging::No);
    // The same battle with other orders at the end. The old copy of the log does not have them.
    mediator.load(id, two_people(), Some(12))?;
    mediator.order(id, SOLDIERS, Order::Overwatch { unit: 1 })?;
    let elsewhere = read(id, "save.jsonl")?;
    assert_eq!(do_they_belong(&elsewhere, &log)?, Belonging::No);
    assert_eq!(
        do_they_belong(&elsewhere, &read(id, "log.jsonl")?)?,
        Belonging::Yes
    );

    // A log that somebody deleted begins again, and it does not have the first orders.
    fs::remove_file(folder.file(id, "log.jsonl"))?;
    mediator.load(id, two_people(), None)?;
    assert_eq!(mediator.check(id)?.log, Belonging::CannotTell);
    mediator.order(id, SOLDIERS, Order::EndTurn {})?;
    assert_eq!(mediator.check(id)?.log, Belonging::CannotTell);
    mediator.load(id, two_people(), Some(0))?;
    mediator.order(id, SOLDIERS, Order::EndTurn {})?;
    assert_eq!(mediator.check(id)?.log, Belonging::Yes);
    Ok(())
}
