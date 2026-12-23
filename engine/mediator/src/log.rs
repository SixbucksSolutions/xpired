//! The log of a battle: everything that a replay cannot tell.
//!
//! It is one file with a JSON object on each line, and it is only ever added to. Loading a battle
//! never needs it.

use std::fs::{File, OpenOptions};
use std::io::{self, Read as _, Seek as _, SeekFrom, Write as _};
use std::path::Path;

use serde::{Deserialize, Serialize};
use uuid::Uuid;
use xpired_engine::battle::Battle;
use xpired_engine::events::{Event, Order, TeamId};

use crate::checksum::Checksum;
use crate::problem::Problem;
use crate::save_file::{bad_setup, check_file, json_line, setup_checksum};

/// One line of a log. Times are in milliseconds since the start of 1970, in UTC.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case", deny_unknown_fields)]
pub enum Entry {
    /// The first line says which battle this is.
    Battle {
        battle_id: Uuid,
        /// The checksum of the third line of a save, which holds the setup.
        setup_checksum: Checksum,
    },
    /// Somebody started the battle or loaded it, and it has this many orders now.
    Opened {
        at: i64,
        /// The build of the game.
        build: String,
        orders: usize,
    },
    /// Somebody gives an order. This is written before it is carried out.
    Order {
        /// Counts from 1. One that was refused gives its number to the next.
        number: usize,
        team: TeamId,
        order: Order,
        /// Why a bot gives it.
        why: Option<String>,
    },
    /// What came of the order.
    Events { number: usize, events: Vec<Event> },
    /// Why the order was not allowed.
    Refused { number: usize, why: String },
    /// The sim engine panicked, or a bot broke the rules. The battle was thrown away.
    Crashed { at: i64, message: String },
    /// Something else went wrong, such as loading or saving.
    Failed { at: i64, message: String },
}

/// The log of a battle that is open.
#[derive(Debug)]
pub(crate) struct Log {
    /// Is gone after the first line that could not be written.
    file: Option<File>,
    /// Why nothing is written any more, until somebody was told.
    notice: Option<String>,
}

impl Log {
    /// Go on with the log of a battle, or begin it.
    pub(crate) fn open(path: &Path, battle_id: Uuid, battle: &Battle) -> Self {
        let mut log = Self {
            file: None,
            notice: None,
        };
        match open_file(path) {
            Ok((file, is_new)) => {
                log.file = Some(file);
                if is_new {
                    match setup_checksum(battle.setup()) {
                        Ok(setup_checksum) => log.write(&Entry::Battle {
                            battle_id,
                            setup_checksum,
                        }),
                        Err(error) => log.give_up(&error.into()),
                    }
                }
            }
            Err(error) => log.give_up(&error),
        }
        log
    }

    /// Write a line at once. The first time that this does not work is also the last.
    pub(crate) fn write(&mut self, entry: &Entry) {
        if let Some(file) = &mut self.file
            && let Err(error) = write_line(file, entry)
        {
            self.give_up(&error);
        }
    }

    fn give_up(&mut self, error: &io::Error) {
        self.file = None;
        self.notice = Some(format!(
            "The log of this battle cannot be written, and the battle goes on without it. {error}"
        ));
    }

    /// Return what the player has to know, only once.
    pub(crate) const fn take_notice(&mut self) -> Option<String> {
        self.notice.take()
    }
}

/// Add a line to a log that exists. Without one, there is nothing to add it to.
///
/// Nobody has to know when this does not work, because they are told of the problem itself.
pub(crate) fn add_to_existing(path: &Path, entry: &Entry) {
    if path.exists()
        && let Ok((mut file, false)) = open_file(path)
    {
        write_line(&mut file, entry).unwrap_or_default();
    }
}

/// Open a log to add to it, and say whether it is empty.
fn open_file(path: &Path) -> io::Result<(File, bool)> {
    let mut options = OpenOptions::new();
    let mut file = options.create(true).read(true).append(true).open(path)?;
    let is_new = file.metadata()?.len() == 0;
    if !is_new {
        let mut last = [0];
        file.seek(SeekFrom::End(-1))?;
        file.read_exact(&mut last)?;
        // The program died, or the disk was full, in the middle of a line.
        if last != *b"\n" {
            file.write_all(b"\n")?;
        }
    }
    Ok((file, is_new))
}

/// Hand a line to the system in one piece, so that it is there even if the program dies next.
fn write_line(file: &mut File, entry: &Entry) -> io::Result<()> {
    let line = json_line(entry)?;
    file.write_all(line.as_bytes())
}

/// Whether a save and a log are about the same battle.
#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum Belonging {
    Yes,
    No,
    /// Some orders are missing in the log, and the others do not decide it.
    CannotTell,
}

/// Say whether a save and a log belong together.
///
/// The battle ID and the checksum of the setup have to match. Then, going through the log from the
/// top, there is a list of orders. An order adds one, and a load cuts the list to the length of that
/// save. If the list is ever equal to the orders in the save, they belong together.
///
/// # Errors
///
/// Returns what is wrong with the save when nobody can read it.
pub fn do_they_belong(save: &[u8], log: &[u8]) -> Result<Belonging, Problem> {
    let save = check_file(save)?;
    let setup = save.read_setup()?;
    let setup_checksum = setup_checksum(&setup).map_err(bad_setup)?;
    let wanted = save.read_orders().collect::<Result<Vec<_>, _>>()?;
    let head = Entry::Battle {
        battle_id: save.label.battle_id,
        setup_checksum,
    };

    let mut lines = log.split(|&byte| byte == b'\n');
    match lines.next().map(serde_json::from_slice::<Entry>) {
        Some(Ok(first)) if first == head => {}
        Some(Ok(Entry::Battle { .. })) => return Ok(Belonging::No),
        _ => return Ok(Belonging::CannotTell),
    }
    let mut answer = Belonging::No;
    // An order is None when the log does not have it, because it could not be written.
    let mut list: Vec<Option<Order>> = Vec::new();
    // A line that is only half there leaves a gap in the numbers, unless it was the last one.
    for entry in lines.filter_map(|line| serde_json::from_slice(line).ok()) {
        match entry {
            Entry::Opened { orders, .. } => list.resize(orders, None),
            Entry::Order { number, order, .. } => {
                list.resize(number.saturating_sub(1), None);
                list.push(Some(order));
            }
            Entry::Battle { .. }
            | Entry::Events { .. }
            | Entry::Refused { .. }
            | Entry::Crashed { .. }
            | Entry::Failed { .. } => continue,
        }
        if list.len() == wanted.len() {
            let mut pairs = list.iter().zip(&wanted);
            if pairs.all(|(known, order)| known.as_ref().is_none_or(|known| known == order)) {
                if list.iter().all(Option::is_some) {
                    return Ok(Belonging::Yes);
                }
                answer = Belonging::CannotTell;
            }
        }
    }
    Ok(answer)
}
