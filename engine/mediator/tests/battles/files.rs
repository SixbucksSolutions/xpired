use std::error::Error;
use std::fs;
use std::process::{Command, Stdio};
use std::time::{SystemTime, UNIX_EPOCH};

use serde_json::Value;
use uuid::Uuid;
use xpired_engine::battle::Battle;
use xpired_engine::events::Order;
use xpired_mediator::log::{Belonging, Entry, do_they_belong};
use xpired_mediator::players::{only_bots, person_against_bot};
use xpired_mediator::problem::ProblemKind;
use xpired_mediator::save_file::FORMAT;

use crate::Tested;
use crate::folder::Folder;
use crate::helpers::{ALIENS, BREAK_THE_HUT, SOLDIERS, doomed_hut, kind_of, mediator, read_save};

const WATCH: Order = Order::Overwatch { unit: 1 };

fn now() -> i64 {
    let since = SystemTime::now().duration_since(UNIX_EPOCH);
    since.map_or(0, |since| i64::try_from(since.as_millis()).unwrap_or(0))
}

fn log_of(folder: &Folder, id: Uuid) -> Result<Vec<Entry>, Box<dyn Error>> {
    let log = fs::read_to_string(folder.file(id, "log.jsonl"))?;
    assert!(log.ends_with('\n'), "The last line has no end.");
    let entries = log.lines().map(serde_json::from_str);
    Ok(entries.collect::<Result<_, _>>()?)
}

/// Play the orders of a log again, from the setup of its save, and compare what comes of them with
/// the log. It has to have each order with its number, and everything that happened, whoever learned
/// of it. Return how many orders there are.
fn play_again(save: &str, played: &[Entry]) -> Result<usize, Box<dyn Error>> {
    let mut setup: Value = serde_json::from_str(save.lines().nth(2).unwrap_or_default())?;
    let setup = serde_json::from_value(setup["battle_setup"].take())?;
    let (mut battle, _) = Battle::new(setup)?;
    for pair in played.chunks(2) {
        let [
            Entry::Order {
                number: given,
                order,
                ..
            },
            rest @ ..,
        ] = pair
        else {
            return Err(format!("{pair:?}").into());
        };
        let events = battle.submit(order.clone())?.events;
        let number = battle.orders().len();
        assert_eq!(*given, number, "The log lacks an order.");
        assert!(
            rest.is_empty() || rest == [Entry::Events { number, events }],
            "Something else happened: {rest:?}"
        );
    }
    Ok(battle.orders().len())
}

#[test]
fn one_bad_save_does_not_hide_the_others() -> Tested {
    let folder = Folder::new();
    let mut mediator = mediator(&folder);
    assert_eq!(mediator.saves()?, []);
    // A folder that cannot be read is not the same as one without saves. Here, a file has its name.
    fs::write(folder.path(), "")?;
    assert_eq!(kind_of(mediator.saves()), Some(ProblemKind::Disk));
    fs::remove_file(folder.path())?;
    let mut start = || mediator.start_from(doomed_hut(), person_against_bot());
    let mut ids = Vec::new();
    for _ in 0..7 {
        ids.push(start()?.battle_id);
    }
    let [good, empty, missing, older, moved, long, folder_instead] = ids[..] else {
        return Err("There are seven.".into());
    };
    let save = |id| folder.file(id, "save.jsonl");
    fs::write(save(empty), "")?;
    fs::remove_file(save(missing))?;
    let text = read_save(&folder, older);
    let right = format!("{{\"format\":{FORMAT}}}");
    fs::write(
        save(older),
        text.replacen(&right, &format!("{{\"format\":{}}}", FORMAT - 1), 1),
    )?;
    fs::copy(save(good), save(moved))?;
    fs::write(save(long), "x".repeat(1_000_000))?;
    fs::remove_file(save(folder_instead))?;
    fs::create_dir_all(save(folder_instead))?;
    // These are not battles.
    fs::write(folder.path().join("notes.txt"), "Nothing")?;
    fs::create_dir_all(folder.path().join("backup"))?;
    // Nobody can load this one, because she looks only for the usual way to write an ID.
    let without_hyphens = Uuid::new_v4().simple().to_string();
    fs::create_dir_all(folder.path().join(without_hyphens))?;

    let saves = mediator.saves()?;
    assert_eq!(saves.len(), 7);
    let kind = |id| {
        let found = saves.iter().find(|save| save.battle_id == id);
        found.map(|save| {
            let kind = save.problem.as_ref().map(|problem| problem.kind);
            (save.label.is_some(), kind)
        })
    };
    assert_eq!(kind(good), Some((true, None)));
    assert_eq!(kind(empty), Some((false, Some(ProblemKind::File))));
    assert_eq!(kind(missing), Some((false, Some(ProblemKind::Missing))));
    assert_eq!(kind(older), Some((true, Some(ProblemKind::Format))));
    assert_eq!(kind(moved), Some((false, Some(ProblemKind::File))));
    assert_eq!(kind(long), Some((false, Some(ProblemKind::File))));
    let (has_label, _) = kind(folder_instead).ok_or("It has to be in the list.")?;
    assert!(!has_label);
    Ok(())
}

#[test]
fn the_newest_save_is_the_first() -> Tested {
    let folder = Folder::new();
    let mut mediator = mediator(&folder);
    let mut ids = Vec::new();
    for time in [20, 30, 10] {
        let before = now();
        let id = mediator
            .start_from(doomed_hut(), person_against_bot())?
            .battle_id;
        let saved_at = mediator.check(id)?.label.saved_at;
        assert!((before..=now()).contains(&saved_at));
        // The list does not check the file, so the time in it can be changed for this.
        let text = read_save(&folder, id);
        let (before, after) = text.split_once("\"saved_at\":").ok_or("No time")?;
        let (_, after) = after.split_once('}').ok_or("No end")?;
        let text = format!("{before}\"saved_at\":{time}}}{after}");
        fs::write(folder.file(id, "save.jsonl"), text)?;
        ids.push(id);
    }
    // Nobody can tell how old this one is, so it comes after all of them.
    let unknown = mediator
        .start_from(doomed_hut(), person_against_bot())?
        .battle_id;
    fs::write(folder.file(unknown, "save.jsonl"), "Nonsense")?;
    let listed = mediator.saves()?.into_iter().map(|save| save.battle_id);
    assert_eq!(
        listed.collect::<Vec<_>>(),
        [ids[1], ids[0], ids[2], unknown]
    );
    Ok(())
}

#[test]
fn the_log_has_everything_that_a_replay_cannot_tell() -> Tested {
    let folder = Folder::new();
    let start = now();
    let mut mediator = mediator(&folder);
    let id = mediator
        .start_from(doomed_hut(), person_against_bot())?
        .battle_id;
    let reload = mediator.order(id, SOLDIERS, Order::Reload { unit: 1 });
    assert_eq!(kind_of(reload), Some(ProblemKind::Refused));
    mediator.order(id, SOLDIERS, BREAK_THE_HUT)?;
    mediator.order(id, SOLDIERS, Order::EndTurn {})?;
    let good = read_save(&folder, id);
    fs::write(folder.file(id, "save.jsonl"), "Nonsense")?;
    let load = mediator.load(id, person_against_bot(), None);
    assert_eq!(kind_of(load), Some(ProblemKind::File));
    fs::write(folder.file(id, "save.jsonl"), &good)?;
    let failed = now();
    mediator.load(id, person_against_bot(), Some(1))?;

    let log = log_of(&folder, id)?;
    let [
        Entry::Battle { battle_id, .. },
        Entry::Opened {
            orders: 0,
            build,
            at: started_at,
        },
        Entry::Order {
            number: 1,
            team: SOLDIERS,
            order: Order::Reload { unit: 1 },
            why: None,
        },
        Entry::Refused { number: 1, why },
        Entry::Order {
            number: 1,
            order: BREAK_THE_HUT,
            ..
        },
        Entry::Events { number: 1, events },
        Entry::Order { number: 2, .. },
        Entry::Events { number: 2, .. },
        bots @ ..,
        Entry::Failed {
            message,
            at: failed_at,
            location: None,
        },
        Entry::Opened {
            orders: 1,
            at: loaded_at,
            ..
        },
    ] = &*log
    else {
        return Err(format!("{log:#?}").into());
    };
    assert_eq!((*battle_id, build.as_str()), (id, "Test"));
    assert_eq!(why, "Unit 1 is already loaded.");
    assert!(events.len() > 1);
    assert!(message.contains("damaged"), "{message}");
    let times = [start, *started_at, *failed_at, failed, *loaded_at, now()];
    assert!(times.is_sorted(), "{times:?}");
    // After the refused order, nothing is left out before the save that failed to load.
    let played = log.get(4..log.len() - 2).unwrap_or_default();
    assert_eq!(play_again(&good, played)?, 2 + bots.len() / 2);
    assert!(bots.len() >= 2);
    for pair in bots.chunks(2) {
        let [
            Entry::Order {
                number,
                team: ALIENS,
                why,
                ..
            },
            Entry::Events { number: same, .. },
        ] = pair
        else {
            return Err(format!("{pair:?}").into());
        };
        assert_eq!(number, same);
        assert!(why.is_some());
    }
    Ok(())
}

#[test]
fn a_log_names_no_folder() -> Tested {
    let folder = Folder::new();
    let mut mediator = mediator(&folder);
    let id = mediator
        .start_from(doomed_hut(), person_against_bot())?
        .battle_id;
    // She writes a save to `save.tmp` first, so a folder with that name makes it fail.
    fs::create_dir_all(folder.file(id, "save.tmp"))?;
    let update = mediator.order(id, SOLDIERS, WATCH)?;
    fs::remove_file(folder.file(id, "save.jsonl"))?;
    let load = mediator.load(id, person_against_bot(), None);
    assert_eq!(kind_of(load), Some(ProblemKind::Missing));
    let log = fs::read_to_string(folder.file(id, "log.jsonl"))?;
    assert_eq!(log.matches("{\"failed\"").count(), 2);
    let name = folder.path().file_name().and_then(|name| name.to_str());
    let name = name.ok_or("The folder has a name.")?;
    assert!(!log.contains(name) && !update.notices.concat().contains(name));
    Ok(())
}

#[test]
fn a_battle_goes_on_when_the_disk_refuses() -> Tested {
    let folder = Folder::new();
    let mut mediator = mediator(&folder);
    let id = mediator
        .start_from(doomed_hut(), person_against_bot())?
        .battle_id;
    // Nothing can be written to a file when a folder has its name.
    fs::remove_file(folder.file(id, "log.jsonl"))?;
    fs::create_dir_all(folder.file(id, "log.jsonl"))?;
    let opened = mediator.load(id, person_against_bot(), None)?;
    assert_eq!(opened.notices.len(), 1);
    fs::create_dir_all(folder.file(id, "save.tmp"))?;
    let old = read_save(&folder, id);
    let update = mediator.order(id, SOLDIERS, WATCH)?;
    // She said it about the log already, and this one is about the save.
    let [notice] = &*update.notices else {
        return Err(format!("{:?}", update.notices).into());
    };
    assert!(notice.starts_with("The battle could not be saved."));
    assert_eq!(read_save(&folder, id), old);

    fs::remove_dir(folder.file(id, "save.tmp"))?;
    let update = mediator.order(id, SOLDIERS, Order::EndTurn {})?;
    assert_eq!(update.notices, <[String; 0]>::default());
    let save = mediator.check(id)?;
    assert!(save.orders > 2);
    assert_eq!(save.log, Belonging::CannotTell);
    Ok(())
}

#[test]
fn a_log_goes_on_after_half_a_line() -> Tested {
    let folder = Folder::new();
    let mut mediator = mediator(&folder);
    let id = mediator
        .start_from(doomed_hut(), person_against_bot())?
        .battle_id;
    mediator.order(id, SOLDIERS, WATCH)?;
    let path = folder.file(id, "log.jsonl");
    let half = fs::read_to_string(&path)?;
    let half = format!("{half}{{\"order\":{{\"number\":2,");
    fs::write(&path, &half)?;
    mediator.load(id, person_against_bot(), None)?;
    mediator.order(id, SOLDIERS, Order::EndTurn {})?;
    let log = fs::read_to_string(&path)?;
    assert!(log.starts_with(&format!("{half}\n{{\"opened\"")));
    assert_eq!(mediator.check(id)?.log, Belonging::Yes);
    Ok(())
}

/// A number that no battle can have comes from a damaged log. If the list of its orders got that
/// long, this would run out of memory or panic.
#[test]
fn a_log_with_an_absurd_number_gets_an_answer() -> Tested {
    let folder = Folder::new();
    let mut mediator = mediator(&folder);
    let id = mediator
        .start_from(doomed_hut(), person_against_bot())?
        .battle_id;
    for _ in 0..3 {
        mediator.order(id, SOLDIERS, Order::EndTurn {})?;
    }
    let save = read_save(&folder, id);
    let right = log_of(&folder, id)?;
    let is_order = |entry: &Entry| matches!(entry, Entry::Order { .. });
    let orders: Vec<usize> = (0..right.len())
        .filter(|&at| is_order(&right[at]))
        .collect();
    let [_, second, .., last] = orders[..] else {
        return Err(format!("{right:?}").into());
    };
    let answer = |log: &[Entry]| -> Result<Belonging, Box<dyn Error>> {
        let lines = log.iter().map(serde_json::to_string);
        let lines = lines.collect::<Result<Vec<_>, _>>()?;
        Ok(do_they_belong(
            save.as_bytes(),
            lines.join("\n").as_bytes(),
        )?)
    };
    assert_eq!(answer(&right)?, Belonging::Yes);
    for absurd in [1_000_000_000_000_000_000, usize::MAX] {
        let changed = |line: usize| {
            let mut log = right.clone();
            if let Entry::Opened { orders: number, .. } | Entry::Order { number, .. } =
                &mut log[line]
            {
                *number = absurd;
            }
            log
        };
        // The orders after it have their right numbers, and all of them are there.
        assert_eq!(answer(&changed(1))?, Belonging::Yes);
        // The next order has its right number, so only this one is missing.
        assert_eq!(answer(&changed(second))?, Belonging::CannotTell);
        // Nothing after it says that the battle ever had as many orders as the save.
        assert_eq!(answer(&changed(last))?, Belonging::No);
        let mut opened = right[..last].to_vec();
        opened.push(changed(1)[1].clone());
        assert_eq!(answer(&opened)?, Belonging::No);
    }
    Ok(())
}

#[test]
fn the_log_is_complete_when_the_program_dies() -> Tested {
    // Start a program in which bots play a battle, and kill it in the middle. Nothing in it gets to
    // run after that, so this shows what is on the disk at any moment. If the battle was over
    // before, try again.
    for _ in 0..20 {
        let folder = Folder::new();
        let mut program = Command::new(env!("CARGO_BIN_EXE_battles"))
            .arg("--folder")
            .arg(folder.path())
            .arg("play")
            .stdout(Stdio::null())
            .spawn()?;
        let mut found = None;
        while found.is_none() && program.try_wait()?.is_none() {
            let saves = mediator(&folder).saves()?;
            found = saves.into_iter().map(|save| save.battle_id).find(|&id| {
                let log = fs::metadata(folder.file(id, "log.jsonl"));
                log.is_ok_and(|log| log.len() > 5_000)
            });
        }
        program.kill()?;
        program.wait()?;
        let Some(id) = found else { continue };
        let log = log_of(&folder, id)?;
        let mut mediator = mediator(&folder);
        // Until the bots have played to the end, the only save is the one from the start.
        if mediator.check(id)?.orders > 0 {
            continue;
        }
        // The log gets an order before it is carried out, and its events after that. So only the last
        // order can be without its events.
        let [
            Entry::Battle { .. },
            Entry::Opened { orders: 0, .. },
            played @ ..,
        ] = &*log
        else {
            return Err(format!("{log:?}").into());
        };
        assert!(play_again(&read_save(&folder, id), played)? > 1);
        assert!(mediator.load(id, only_bots(), None)?.is_over);
        assert_eq!(mediator.check(id)?.log, Belonging::Yes);
        return Ok(());
    }
    Err("The program was always faster than this test.".into())
}
