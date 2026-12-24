//! One battle is open at most, and nobody loses it without being asked.

use std::collections::BTreeMap;
use std::fs;
use std::io;
use std::path::{Path, PathBuf};

use uuid::Uuid;
use xpired_engine::events::Order;
use xpired_engine::seed::Seed;
use xpired_mediator::log::Entry;
use xpired_mediator::mediator::SimMediator;
use xpired_mediator::players::{Players, only_bots, person_against_bot};
use xpired_mediator::problem::{Problem, ProblemKind};

use crate::Tested;
use crate::engine_helpers::{at, soldier};
use crate::folder::Folder;
use crate::helpers::{SOLDIERS, doomed_hut, kind_of, mediator, read_save};

const WATCH: Order = Order::Overwatch { unit: 1 };
const NOT_OPEN: Option<ProblemKind> = Some(ProblemKind::NotOpen);
const UNSAVED: Option<ProblemKind> = Some(ProblemKind::Unsaved);

/// Everything on the disk: each file with what is in it, and each folder with `None`.
fn files_in(folder: &Path) -> io::Result<BTreeMap<PathBuf, Option<Vec<u8>>>> {
    let mut found = BTreeMap::new();
    for entry in fs::read_dir(folder)? {
        let path = entry?.path();
        if path.is_dir() {
            found.extend(files_in(&path)?);
            found.insert(path, None);
        } else {
            let bytes = fs::read(&path)?;
            found.insert(path, Some(bytes));
        }
    }
    Ok(found)
}

fn start(mediator: &mut SimMediator) -> Result<Uuid, Problem> {
    let opened = mediator.start_from(doomed_hut(), person_against_bot())?;
    Ok(opened.battle_id)
}

/// Make every try to save a battle fail. She writes a save to `save.tmp` first, and a folder with that
/// name is in the way.
fn block_saves(folder: &Folder, id: Uuid) -> io::Result<()> {
    fs::create_dir_all(folder.file(id, "save.tmp"))
}

/// Ask for a battle in every way there is, and return what kind of problem each call had.
fn ask_for(mediator: &mut SimMediator, id: Uuid) -> [Option<ProblemKind>; 5] {
    [
        kind_of(mediator.order(id, SOLDIERS, WATCH)),
        kind_of(mediator.update(id, SOLDIERS, 0)),
        kind_of(mediator.preview(id, SOLDIERS, 1, at(3, 4))),
        kind_of(mediator.close(id)),
        kind_of(mediator.close_without_saving(id)),
    ]
}

#[test]
fn a_call_about_another_battle_only_adds_a_line_to_the_log() -> Tested {
    let folder = Folder::new();
    let mut mediator = mediator(&folder);
    let first = start(&mut mediator)?;
    let second = start(&mut mediator)?;
    let known = mediator.update(second, SOLDIERS, 0)?;
    let mut files = files_in(folder.path())?;
    let path = folder.file(second, "log.jsonl");
    let log = fs::read_to_string(&path)?;
    // The first battle was open until the second one began. Nobody has ever heard of the other ID.
    let others = [first, Uuid::new_v4()];
    for other in others {
        assert_eq!(ask_for(&mut mediator, other), [NOT_OPEN; 5]);
    }

    assert_eq!(mediator.update(second, SOLDIERS, 0)?, known);
    let longer = fs::read_to_string(&path)?;
    let added = longer.strip_prefix(&log).ok_or("The log has changed.")?;
    let added = added.lines().map(|line| match serde_json::from_str(line) {
        Ok(Entry::WrongBattle { battle_id, .. }) => Some(battle_id),
        _ => None,
    });
    let expected = others.into_iter().flat_map(|other| [Some(other); 5]);
    assert_eq!(added.collect::<Vec<_>>(), expected.collect::<Vec<_>>());
    files.insert(path, Some(longer.into_bytes()));
    assert_eq!(files_in(folder.path())?, files);

    // While no battle is open, there is no log that this belongs to.
    mediator.close(second)?;
    assert_eq!(ask_for(&mut mediator, second), [NOT_OPEN; 5]);
    assert_eq!(ask_for(&mut mediator, first), [NOT_OPEN; 5]);
    assert_eq!(files_in(folder.path())?, files);
    Ok(())
}

#[test]
fn a_battle_that_cannot_be_opened_leaves_the_open_one_alone() -> Tested {
    let folder = Folder::new();
    let mut mediator = mediator(&folder);
    let damaged = start(&mut mediator)?;
    fs::write(folder.file(damaged, "save.jsonl"), "Nonsense")?;
    let good = start(&mut mediator)?;
    let open = start(&mut mediator)?;
    mediator.order(open, SOLDIERS, WATCH)?;
    let known = mediator.update(open, SOLDIERS, 0)?;
    let mut files = files_in(folder.path())?;
    let failed_log = folder.file(damaged, "log.jsonl");

    let mut crowded = doomed_hut();
    crowded.units.push(soldier(9, at(0, 4)));
    let people = person_against_bot;
    let answers = [
        kind_of(mediator.load(damaged, people(), None)),
        kind_of(mediator.start_again(damaged, people())),
        kind_of(mediator.load(Uuid::new_v4(), people(), None)),
        kind_of(mediator.load(good, Players::new(), None)),
        kind_of(mediator.start_again(good, Players::new())),
        kind_of(mediator.start(Seed::from(1), Players::new())),
        kind_of(mediator.start_from(crowded, people())),
    ];
    let expected = [
        ProblemKind::File,
        ProblemKind::File,
        ProblemKind::Missing,
        ProblemKind::Mistake,
        ProblemKind::Mistake,
        ProblemKind::Mistake,
        ProblemKind::Mistake,
    ];
    assert_eq!(answers, expected.map(Some));

    // Only the log of the damaged save says something about it.
    let failed = fs::read(&failed_log)?;
    let lines = String::from_utf8_lossy(&failed).into_owned();
    assert_eq!(lines.matches("{\"failed\"").count(), 2);
    files.insert(failed_log, Some(failed));
    assert_eq!(files_in(folder.path())?, files);
    assert_eq!(mediator.update(open, SOLDIERS, 0)?, known);
    mediator.order(open, SOLDIERS, Order::EndTurn {})?;
    mediator.check(open)?;
    Ok(())
}

#[test]
fn a_battle_that_could_not_be_saved_stays_open_until_the_player_agrees() -> Tested {
    let folder = Folder::new();
    let mut mediator = mediator(&folder);
    let damaged = start(&mut mediator)?;
    fs::write(folder.file(damaged, "save.jsonl"), "Nonsense")?;
    let other = start(&mut mediator)?;
    let open = start(&mut mediator)?;
    // Everything is saved, so nobody has to be asked, and this must not become a habit.
    let habit = mediator.close_without_saving(open);
    assert_eq!(kind_of(habit), Some(ProblemKind::Mistake));
    block_saves(&folder, open)?;
    mediator.order(open, SOLDIERS, WATCH)?;
    let known = mediator.update(open, SOLDIERS, 0)?;
    let files = files_in(folder.path())?;

    let people = person_against_bot;
    let answers = [
        kind_of(mediator.load(other, people(), None)),
        // To go back in the same battle would lose the last order too.
        kind_of(mediator.load(open, people(), Some(0))),
        kind_of(mediator.start_random(people())),
        kind_of(mediator.start(Seed::from(1), people())),
        kind_of(mediator.start_from(doomed_hut(), people())),
        kind_of(mediator.start_again(other, people())),
        kind_of(mediator.close(open)),
    ];
    assert_eq!(answers, [UNSAVED; 7]);
    let problem = mediator.close(open).err().ok_or("It is not saved.")?;
    assert!(problem.detail.is_some(), "Nobody knows why.");
    assert_eq!(files_in(folder.path())?, files);
    assert_eq!(mediator.update(open, SOLDIERS, 0)?, known);
    // Nobody is asked to give up a battle for one that cannot be opened.
    let load = mediator.load(damaged, people(), None);
    assert_eq!(kind_of(load), Some(ProblemKind::File));

    // As soon as an order can be saved, there is nothing to lose any more.
    fs::remove_dir(folder.file(open, "save.tmp"))?;
    mediator.order(open, SOLDIERS, Order::EndTurn {})?;
    mediator.load(other, people(), None)?;
    mediator.load(open, people(), None)?;

    // The other way out is that the player agrees.
    let saved = read_save(&folder, open);
    block_saves(&folder, open)?;
    mediator.order(open, SOLDIERS, Order::EndTurn {})?;
    assert_eq!(kind_of(mediator.close_without_saving(other)), NOT_OPEN);
    assert_eq!(kind_of(mediator.load(other, people(), None)), UNSAVED);
    mediator.close_without_saving(open)?;
    assert_eq!(kind_of(mediator.update(open, SOLDIERS, 0)), NOT_OPEN);
    mediator.load(other, people(), None)?;
    assert_eq!(read_save(&folder, open), saved);
    Ok(())
}

/// The disk can refuse right after the new battle has taken the place of the old one. The old one is
/// saved, so it is closed all the same.
#[test]
fn a_battle_that_begins_without_a_save_is_open_and_not_saved() -> Tested {
    let folder = Folder::new();
    let mut mediator = mediator(&folder);
    let old = start(&mut mediator)?;
    // Windows renames no folder while a file in it is open, such as a log. So this battle gets none,
    // because a folder is in its place.
    mediator.close(old)?;
    fs::remove_file(folder.file(old, "log.jsonl"))?;
    fs::create_dir_all(folder.file(old, "log.jsonl"))?;
    mediator.load(old, person_against_bot(), None)?;
    // A file has the name of the folder with all battles, so she can make no folder in it.
    let elsewhere = Folder::new();
    fs::rename(folder.path(), elsewhere.path())?;
    fs::write(folder.path(), "")?;
    let opened = mediator.start_from(doomed_hut(), person_against_bot())?;
    let new = opened.battle_id;
    let [save, log] = &*opened.notices else {
        return Err(format!("{:?}", opened.notices).into());
    };
    assert!(save.starts_with("The battle could not be saved."));
    assert!(log.starts_with("The log of this battle cannot be written"));
    assert_eq!(kind_of(mediator.update(old, SOLDIERS, 0)), NOT_OPEN);
    mediator.order(new, SOLDIERS, WATCH)?;
    assert_eq!(kind_of(start(&mut mediator)), UNSAVED);

    // The disk works again. Now the next order makes the folder, and the save has everything.
    fs::remove_file(folder.path())?;
    fs::rename(elsewhere.path(), folder.path())?;
    mediator.order(new, SOLDIERS, Order::EndTurn {})?;
    assert!(mediator.check(new)?.orders > 2);
    mediator.load(old, person_against_bot(), None)?;
    Ok(())
}

#[test]
fn bots_that_end_a_loaded_battle_without_a_save_leave_it_open_and_not_saved() -> Tested {
    let folder = Folder::new();
    let mut mediator = mediator(&folder);
    let begun = start(&mut mediator)?;
    let old = start(&mut mediator)?;
    block_saves(&folder, begun)?;
    let opened = mediator.load(begun, only_bots(), None)?;
    assert!(opened.is_over);
    assert_eq!(opened.notices.len(), 1);
    assert_eq!(
        kind_of(mediator.load(old, person_against_bot(), None)),
        UNSAVED
    );
    mediator.close_without_saving(begun)?;
    mediator.load(old, person_against_bot(), None)?;
    assert_eq!(mediator.check(begun)?.orders, 0);
    Ok(())
}
