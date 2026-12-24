//! Saves that notice a rule or a layout that changes without a new `FORMAT`.
//!
//! They hold the same battles as `engine/tests/recordings`. Python wrote them, so they also show that
//! both checksums are what other programs make of the same lines.

use std::collections::BTreeSet;
use std::error::Error;
use std::ffi::OsString;
use std::fs;
use std::path::Path;

use serde_json::Value;
use uuid::Uuid;
use xpired_engine::events::Order;
use xpired_mediator::log::Belonging;
use xpired_mediator::players::Player;
use xpired_mediator::problem::ProblemKind;

use crate::Tested;
use crate::folder::Folder;
use crate::helpers::{ALIENS, SOLDIERS, mediator, read_save};

const WHAT_TO_DO: &str = "\
Battles that people have saved would be lost.
  Has a rule, an event or the layout of a save changed, and not on purpose? Then undo it.
  Was it on purpose? Then raise FORMAT in engine/mediator/src/save_file.rs, unless you have, and the
  one of the recordings if AGENTS.md says so. Then run `uv run python tests/write_saved_battles.py`.";

fn files_in(folder: &str) -> Result<BTreeSet<OsString>, Box<dyn Error>> {
    let folder = Path::new(env!("CARGO_MANIFEST_DIR")).join(folder);
    let names = fs::read_dir(folder)?.map(|file| Ok(file?.file_name()));
    names.collect()
}

#[test]
#[expect(clippy::panic, reason = "An error would be printed on a single line")]
fn every_save_can_be_opened_and_is_written_again_in_the_same_bytes() -> Tested {
    let names = files_in("tests/saves")?;
    assert!(!names.is_empty());
    assert_eq!(names, files_in("../tests/recordings")?);
    for name in names {
        let path = Path::new(env!("CARGO_MANIFEST_DIR")).join("tests/saves");
        let save = fs::read_to_string(path.join(&name))?;
        if let Err(problem) = check(&save) {
            panic!("{}: {problem}\n{WHAT_TO_DO}", name.display());
        }
    }
    Ok(())
}

fn check(save: &str) -> Tested {
    let folder = Folder::new();
    let mut mediator = mediator(&folder);
    let mut lines = save.lines().skip(1).map(serde_json::from_str::<Value>);
    let mut next = || lines.next().ok_or("The save ends too early.");
    let label = next()??["label"].take();
    let id: Uuid = serde_json::from_value(label["battle_id"].clone())?;
    let path = folder.file(id, "save.jsonl");
    fs::create_dir_all(path.parent().ok_or("The file is in a folder.")?)?;
    fs::write(path, save)?;
    let checked = mediator.check(id).map_err(|problem| {
        let detail = problem.detail.unwrap_or_default();
        let is_old = problem.kind == ProblemKind::Format;
        let hint = if is_old {
            " Has FORMAT just gone up?"
        } else {
            ""
        };
        format!("{} {detail}{hint}", problem.message)
    })?;
    if checked.log != Belonging::CannotTell {
        return Err("There is no log.".into());
    }

    // Two people play the same battle again, and she writes the save this time.
    let setup = serde_json::from_value(next()??["battle_setup"].take())?;
    let people = [(SOLDIERS, Player::Person), (ALIENS, Player::Person)];
    let again = mediator.start_from(setup, people.into())?.battle_id;
    let mut team = SOLDIERS;
    for _ in 0..checked.orders {
        let order: Order = serde_json::from_value(next()??["order"].take())?;
        let is_end = order == Order::EndTurn {};
        mediator.order(again, team, order)?;
        if is_end {
            team = if team == SOLDIERS { ALIENS } else { SOLDIERS };
        }
    }
    let written = read_save(&folder, again);
    let time = mediator.check(again)?.label.saved_at;
    // The new save has another ID and another time, so put these into the old one.
    let expected = save
        .replace(&id.to_string(), &again.to_string())
        .replace("\"saved_at\":0}", &format!("\"saved_at\":{time}}}"));
    let pairs = expected.lines().zip(written.lines());
    // The checksum of the file covers the ID and the time, so it is different.
    let mut pairs = pairs.filter(|(line, _)| !line.starts_with("{\"file_checksum\""));
    if let Some((before, now)) = pairs.find(|(before, now)| before != now) {
        return Err(
            format!("A line is different.\n  Saved: {before:.500}\n  Now:   {now:.500}").into(),
        );
    }
    if expected.lines().count() == written.lines().count() {
        Ok(())
    } else {
        Err("It has another number of lines now.".into())
    }
}
