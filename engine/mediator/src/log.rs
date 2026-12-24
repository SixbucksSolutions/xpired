//! The log of a battle, for finding out later what went wrong.
//!
//! It is one file with a JSON object on each line, and it is only ever added to. It has what a save
//! does not: every event, which build of the game it was, why a bot gave an order, what was refused,
//! a call that meant another battle, and every crash. Loading a battle never needs it.
//!
//! It gives away everything about a battle, so a game MUST NOT show it to a player who is still
//! playing.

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

/// One line of a log. In every one of them, `at` is a time in milliseconds since the start of 1970,
/// in UTC.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case", deny_unknown_fields)]
pub enum Entry {
    /// The first line says which battle this is.
    Battle {
        /// The same as in the label of the save.
        battle_id: Uuid,
        /// The checksum of the third line of a save, which holds the setup.
        setup_checksum: Checksum,
    },
    /// Somebody started the battle or loaded it.
    Opened {
        /// When that was.
        at: i64,
        /// The build of the game, as [`SimMediator::new`](crate::mediator::SimMediator::new) got it.
        build: String,
        /// How many orders the battle had then. After going back, that is fewer than before.
        orders: usize,
    },
    /// Somebody gives an order. This is written before it is carried out, so that an order that
    /// crashes the sim engine is in the log.
    Order {
        /// Counts from 1. One that was refused gives its number to the next.
        number: usize,
        /// The team that gives it.
        team: TeamId,
        /// What it says.
        order: Order,
        /// Why a bot gives it. A person does not say.
        why: Option<String>,
    },
    /// What came of an order, with everything that happened and not only what one team learned.
    Events {
        /// The number of the order.
        number: usize,
        /// In the order in which they happened.
        events: Vec<Event>,
    },
    /// An order was not allowed.
    Refused {
        /// The number of the order.
        number: usize,
        /// What the rules, or the `SimMediator`, have against it.
        why: String,
    },
    /// The sim engine panicked, or a bot broke the rules. The battle was closed.
    Crashed {
        /// When that was.
        at: i64,
        /// What the sim engine said, or what the bot did wrong.
        message: String,
        /// Where it panicked. A bot that broke the rules did not panic, so it has none.
        location: Option<CodeLocation>,
    },
    /// Somebody asked for another battle while this one was open. Nothing came of it. The program that
    /// calls the `SimMediator` has mixed up its battles.
    WrongBattle {
        /// When that was.
        at: i64,
        /// The ID that it asked for.
        battle_id: Uuid,
    },
    /// Loading or saving did not work.
    Failed {
        /// When that was.
        at: i64,
        /// What the player was told, and any detail.
        message: String,
        /// Where the sim engine panicked, if it did that while it played the battle again.
        location: Option<CodeLocation>,
    },
}

/// Where in the code a panic was.
///
/// It has names of files and functions, and no values. So nothing about a battle is in it.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct CodeLocation {
    /// The file with the line that panicked.
    pub file: String,
    /// Counts from 1.
    pub line: u32,
    /// Which function had called which at that moment, with the last call at the top. It has a line of
    /// text for the name of each function, and mostly one more for its file and line.
    pub backtrace: String,
}

/// A battle can go on without its log. So nothing in here returns an error: the first line that
/// cannot be written closes the log for good, and leaves a notice for the player.
#[derive(Debug)]
pub(crate) struct Log {
    /// Is `None` once the log has been closed like that.
    file: Option<File>,
    /// Why nothing is written any more. It is `None` again as soon as somebody took it.
    notice: Option<String>,
}

impl Log {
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

    pub(crate) const fn take_notice(&mut self) -> Option<String> {
        self.notice.take()
    }
}

/// Write about a save that did not load. Without a log, or when this fails, nothing happens: the
/// player is told of the problem itself anyway.
pub(crate) fn add_to_existing(path: &Path, entry: &Entry) {
    if path.exists()
        && let Ok((mut file, false)) = open_file(path)
    {
        write_line(&mut file, entry).unwrap_or_default();
    }
}

/// Open a log for adding lines, and say whether it is new.
///
/// With `append`, every write goes to the end of the file, wherever `seek` went before.
fn open_file(path: &Path) -> io::Result<(File, bool)> {
    let mut options = OpenOptions::new();
    let mut file = options.create(true).read(true).append(true).open(path)?;
    let is_new = file.metadata()?.len() == 0;
    // If the program died or the disk was full in the middle of a line, the last byte is no line
    // feed. Then this adds one. The half line stays as it is, and the next entry gets a line of its
    // own.
    if !is_new {
        let mut last = [0];
        file.seek(SeekFrom::End(-1))?;
        file.read_exact(&mut last)?;
        if last != *b"\n" {
            file.write_all(b"\n")?;
        }
    }
    Ok((file, is_new))
}

/// Hand a whole line to the system in one piece. A `File` in Rust keeps nothing back, so the line
/// is safe even if the program dies right after this. If the computer loses its power, the last
/// lines can be gone.
fn write_line(file: &mut File, entry: &Entry) -> io::Result<()> {
    let line = json_line(entry)?;
    file.write_all(line.as_bytes())
}

/// Whether a save and a log are about the same battle, with the same orders.
#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum Belonging {
    /// The log has every order of the save.
    Yes,
    /// The log is about another battle, or was never at the orders of this save.
    No,
    /// There is no log, it does not begin with which battle it is about, or it lacks some orders and
    /// the others fit.
    CannotTell,
}

/// Say whether a save and a log belong together. Both are given as the bytes of the whole file.
///
/// The battle ID and the checksum of the setup have to match. Then this goes through the log from the
/// top, and keeps a list of the orders so far. An order adds one, or takes the place of a refused
/// one. A line about loading cuts the list to the number of orders that the battle had then. If the
/// list is ever equal to the orders in the save, they belong together.
///
/// A damaged log can have a number that is far too high. That stands for a battle that is longer than
/// the save, like any other number above that of its last order.
///
/// # Errors
///
/// Returns what is wrong with the save when its lines cannot be read. The battle is not played again
/// for this, so a save with an order that is not allowed gives no error.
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
    // This follows the log like a story, and `list` is what the battle looked like at each point of
    // it. With three orders, going back to the first and giving another one looks like this:
    //
    //     Order 1, 2, 3        [a, b, c]
    //     Opened, orders: 1    [a]
    //     Order 2              [a, d]
    //
    // A `None` in the list is an order that the log lacks, because it could not be written.
    // `resize` makes the list shorter or fills it up with those. If the battle is opened with 3
    // orders after the last line above, it is [a, d, None].
    //
    // The number can come from a damaged log, and be so high that no memory is enough for the list.
    // So the list ends a little after the orders of the save. Whatever comes later in it would never
    // be compared: a longer list is not equal to the save, and a cut takes the end away first.
    let longest = wanted.len() + 1;
    let mut answer = Belonging::No;
    let mut list: Vec<Option<Order>> = Vec::new();
    // A line that cannot be read is skipped. If it was an order, the number of the next one shows
    // the gap.
    for entry in lines.filter_map(|line| serde_json::from_slice(line).ok()) {
        match entry {
            Entry::Opened { orders, .. } => list.resize(orders.min(longest), None),
            Entry::Order { number, order, .. } => {
                list.resize(number.saturating_sub(1).min(longest), None);
                list.push(Some(order));
            }
            Entry::Battle { .. }
            | Entry::Events { .. }
            | Entry::Refused { .. }
            | Entry::Crashed { .. }
            | Entry::WrongBattle { .. }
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
