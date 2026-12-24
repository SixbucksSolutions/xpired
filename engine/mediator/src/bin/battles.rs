//! Tries out the `SimMediator`: bots play battles, and their saves can be listed and checked.
//!
//! Run it without anything else to see what it can do.

#![expect(
    clippy::print_stdout,
    clippy::print_stderr,
    reason = "A command line prints"
)]

use std::env;
use std::error::Error;
use std::fs;
use std::path::PathBuf;
use std::process::ExitCode;
use std::str::FromStr;
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

use uuid::Uuid;
use xpired_engine::events::TeamId;
use xpired_mediator::log::Belonging;
use xpired_mediator::mediator::{ListedSave, Opened, SimMediator};
use xpired_mediator::players::{only_bots, person_against_bot};
use xpired_mediator::problem::Problem;
use xpired_mediator::save_file::Label;

const HELP: &str = "\
Usage: battles [--folder FOLDER] COMMAND

  play [SEED]        Let bots play a battle to its end, and save it
  list               List the saves, the newest first
  check ID           Ask the five questions about a save
  time ID            Say how long it takes to load a save, and to start its battle again
  back ID ORDERS     Go back to where a battle was after so many orders, and let bots play on
  flip ID BYTE       Change one byte of a save, counted from 1. Do it again to change it back

The battles are in the folder saves/battles unless you name another one.";

const USUAL_SEED: &str = "3";

type Answer = Result<(), Box<dyn Error>>;

fn main() -> ExitCode {
    let words: Vec<String> = env::args().skip(1).collect();
    let mut words: Vec<&str> = words.iter().map(String::as_str).collect();
    let mut folder = PathBuf::from("saves").join("battles");
    if let ["--folder", other, ..] = words.as_slice() {
        folder = PathBuf::from(other);
        words.drain(..2);
    }
    let mediator = SimMediator::new(folder, env!("CARGO_PKG_VERSION"));
    let done = match words.as_slice() {
        ["play"] => play(mediator, USUAL_SEED),
        ["play", seed] => play(mediator, seed),
        ["list"] => list(&mediator),
        ["check", id] => battle(id).and_then(|id| check(&mediator, id)),
        ["time", id] => battle(id).and_then(|id| time(mediator, id)),
        ["back", id, orders] => battle(id).and_then(|id| back(mediator, id, number(orders)?)),
        ["flip", id, byte] => battle(id).and_then(|id| flip(&mediator, id, number(byte)?)),
        _ => {
            println!("{HELP}");
            Ok(())
        }
    };
    if let Err(error) = done {
        eprintln!("{error}");
        let problem = error.downcast_ref::<Problem>();
        if let Some(detail) = problem.and_then(|problem| problem.detail.as_ref()) {
            eprintln!("Reason: {detail}");
        }
        return ExitCode::FAILURE;
    }
    ExitCode::SUCCESS
}

fn number<Number>(word: &str) -> Result<Number, Box<dyn Error>>
where
    Number: FromStr,
{
    let number = word.parse().ok();
    number.ok_or_else(|| format!("This is no number that fits here: {word}").into())
}

fn battle(word: &str) -> Result<Uuid, Box<dyn Error>> {
    let id = Uuid::try_parse(word).ok();
    id.ok_or_else(|| format!("This is not the ID of a battle: {word}").into())
}

fn play(mut mediator: SimMediator, seed: &str) -> Answer {
    let opened = mediator.start(seed.parse()?, only_bots());
    // The problem does not name the seed, because a player must not learn it. Here, somebody is
    // looking for mistakes and needs it.
    let opened = opened.inspect_err(|_| eprintln!("Seed {seed} did not start a battle."))?;
    show_notices(&opened);
    println!("Battle: {}", opened.battle_id);
    check(&mediator, opened.battle_id)
}

fn back(mut mediator: SimMediator, id: Uuid, orders: usize) -> Answer {
    let before = mediator.check(id)?.orders;
    let opened = mediator.load(id, only_bots(), Some(orders))?;
    show_notices(&opened);
    println!("Went back from order {before} to order {orders}, and bots played on from there.");
    check(&mediator, id)
}

/// Starting again makes a new battle, which stays in the folder with a save of its own.
fn time(mut mediator: SimMediator, id: Uuid) -> Answer {
    let start = Instant::now();
    mediator.load(id, person_against_bot(), None)?;
    println!("Load: {} ms", start.elapsed().as_millis());
    let restart = Instant::now();
    mediator.start_again(id, person_against_bot())?;
    println!("Start again: {} ms", restart.elapsed().as_millis());
    Ok(())
}

fn show_notices(opened: &Opened) {
    for notice in &opened.notices {
        println!("{notice}");
    }
}

fn check(mediator: &SimMediator, id: Uuid) -> Answer {
    let save = mediator.check(id)?;
    println!("The save is fine. It has {} orders.", save.orders);
    println!("{}", describe(&save.label));
    println!(
        "{}",
        match save.log {
            Belonging::Yes => "The log belongs to it.",
            Belonging::No => "The log belongs to another battle.",
            Belonging::CannotTell => "Nobody can tell whether the log belongs to it.",
        }
    );
    println!("Folder: {}", mediator.folder_of(id).display());
    Ok(())
}

fn list(mediator: &SimMediator) -> Answer {
    let saves = mediator.saves()?;
    if saves.is_empty() {
        println!("There are no saves yet.");
    }
    for ListedSave {
        battle_id,
        label,
        problem,
    } in saves
    {
        println!("Battle {battle_id}");
        if let Some(label) = label {
            println!("  {}", describe(&label));
        }
        if let Some(problem) = problem {
            println!("  {problem}");
        }
    }
    Ok(())
}

/// Change one byte of a save, to see that somebody notices.
fn flip(mediator: &SimMediator, id: Uuid, number: usize) -> Answer {
    let path = mediator.folder_of(id).join("save.jsonl");
    let mut bytes = fs::read(&path)?;
    let length = bytes.len();
    let byte = number
        .checked_sub(1)
        .and_then(|place| bytes.get_mut(place))
        .ok_or_else(|| format!("The save has the bytes 1 to {length}."))?;
    let old = char::from(*byte).escape_default();
    // `^` is "exclusive or". With 1, it turns over the lowest bit and leaves the other seven: a "3"
    // becomes a "2", and the second time a "3" again.
    *byte ^= 1;
    let new = char::from(*byte).escape_default();
    fs::write(path, bytes)?;
    println!("Byte {number} of {length} was \"{old}\" and is \"{new}\" now.");
    Ok(())
}

fn describe(label: &Label) -> String {
    let turn = label.turn;
    let result = match (label.is_over, label.winner) {
        (false, _) => "it is not over",
        (true, Some(TeamId::Soldiers)) => "the soldiers won",
        (true, Some(TeamId::Aliens)) => "the aliens won",
        (true, None) => "nobody won",
    };
    format!("Turn {turn}, {result}, saved {}", ago(label.saved_at))
}

/// Say how long ago something was. The standard library does not know the local time, so this
/// cannot print the time of day.
fn ago(time: i64) -> String {
    let time = Duration::from_millis(u64::try_from(time).unwrap_or_default());
    let now = SystemTime::now().duration_since(UNIX_EPOCH);
    let seconds = now.unwrap_or_default().saturating_sub(time).as_secs();
    let (count, unit) = match seconds {
        0..60 => return "just now".to_owned(),
        60..3_600 => (seconds / 60, "minute"),
        3_600..86_400 => (seconds / 3_600, "hour"),
        _ => (seconds / 86_400, "day"),
    };
    let end = if count == 1 { "" } else { "s" };
    format!("{count} {unit}{end} ago")
}
