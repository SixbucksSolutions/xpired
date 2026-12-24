//! What a save file looks like, and the first two questions that loading one asks: whether the file
//! is intact, and whether this version can open it.
//!
//! Each line is one JSON object and ends with a single line feed, on every system:
//!
//! ```text
//! {"format":16}
//! {"label":{"battle_id":"...","turn":4,"is_over":false,"winner":null,"saved_at":...}}
//! {"battle_setup":{"seed":"3","max_turns":20,"rules":{...},"map":{...},"units":[...]}}
//! {"order":{"type":"overwatch","unit":2}}
//! {"replay_checksum":{"algo":"sha2-256","value":"..."}}
//! {"file_checksum":{"algo":"sha2-256","value":"..."}}
//! ```
//!
//! There is one `order` line for each order so far, those of every team. Loading starts the battle
//! from its setup and carries them out again.
//!
//! `file_checksum` covers every byte in the lines above it. `replay_checksum` covers every event
//! from the start of the battle on, one in JSON on each line. The events are not in the file.
//!
//! A player who reads the file learns the seed and where every enemy starts.

use std::borrow::Cow;
use std::fmt;
use std::io::{self, BufRead};

use serde::{Deserialize, Serialize};
use uuid::Uuid;
use xpired_engine::events::{BattleSetup, Order, TeamId};

use crate::checksum::Checksum;
use crate::problem::{Problem, ProblemKind};

/// The version of the save files that are read and written here. No other one can be opened.
///
/// It MUST go up when the layout of a save, an event or the logic of a rule changes. Otherwise, an
/// old save would be called damaged, or be blamed on a mistake in the game.
pub const FORMAT: u32 = 16;

/// The first two lines are much shorter than this. Whatever is longer is no save.
const LONGEST_START: u64 = 4096;

/// What the list of saves shows. It is there so that nobody has to play a battle again for a list.
///
/// The rules never read it.
#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Label {
    /// The battle keeps it for as long as it exists. It has to be the name of the folder too.
    pub battle_id: Uuid,
    /// The number of the last turn that began, counted from 1.
    pub turn: u32,
    /// Whether the battle had ended when it was saved.
    pub is_over: bool,
    /// The team that won. It is empty while the battle goes on, and when nobody won.
    pub winner: Option<TeamId>,
    /// In milliseconds since the start of 1970, in UTC.
    pub saved_at: i64,
}

/// One line of a save.
#[derive(Debug, Deserialize, Serialize)]
#[serde(rename_all = "snake_case")]
#[expect(
    clippy::large_enum_variant,
    reason = "There is never more than one of them"
)]
enum Line<'save> {
    Format(u32),
    Label(Label),
    BattleSetup(Cow<'save, BattleSetup>),
    Order(Cow<'save, Order>),
    ReplayChecksum(Checksum),
    FileChecksum(Checksum),
}

impl Line<'_> {
    fn write(&self) -> serde_json::Result<String> {
        json_line(self)
    }
}

/// Write something as JSON on a line of its own. Its end is the same on every system.
pub(crate) fn json_line<Value>(value: &Value) -> serde_json::Result<String>
where
    Value: Serialize,
{
    let mut line = serde_json::to_string(value)?;
    line.push('\n');
    Ok(line)
}

/// A save whose file is intact and has the right format. Nobody has looked at the battle in it yet.
#[derive(Debug)]
pub(crate) struct IntactSave<'text> {
    pub label: Label,
    pub replay_checksum: Checksum,
    /// The lines of the setup and of the orders, as they are in the file.
    pub setup: &'text str,
    pub orders: Vec<&'text str>,
}

/// Write a whole save.
pub(crate) fn write(
    label: Label,
    setup: &BattleSetup,
    orders: &[Order],
    replay_checksum: Checksum,
) -> serde_json::Result<String> {
    let mut text = Line::Format(FORMAT).write()?;
    text.push_str(&Line::Label(label).write()?);
    text.push_str(&setup_line(setup)?);
    for order in orders {
        text.push_str(&Line::Order(Cow::Borrowed(order)).write()?);
    }
    text.push_str(&Line::ReplayChecksum(replay_checksum).write()?);
    let checksum = Checksum::of(text.as_bytes());
    text.push_str(&Line::FileChecksum(checksum).write()?);
    Ok(text)
}

/// Return the checksum of a setup, which is that of its whole line in a save.
pub(crate) fn setup_checksum(setup: &BattleSetup) -> serde_json::Result<Checksum> {
    setup_line(setup).map(|line| Checksum::of(line.as_bytes()))
}

fn setup_line(setup: &BattleSetup) -> serde_json::Result<String> {
    Line::BattleSetup(Cow::Borrowed(setup)).write()
}

/// Ask whether a file is intact, and then whether this version can open it.
pub(crate) fn check_file(bytes: &[u8]) -> Result<IntactSave<'_>, Problem> {
    let text = str::from_utf8(bytes).map_err(damaged)?;
    let without_end = text
        .strip_suffix('\n')
        .ok_or_else(|| damaged("The last line has no end."))?;
    let start_of_last = without_end.rfind('\n').map_or(0, |end| end + 1);
    let (above, last) = text.split_at(start_of_last);
    let right = Line::FileChecksum(Checksum::of(above.as_bytes()));
    if last != right.write().map_err(damaged)? {
        return Err(match serde_json::from_str(last) {
            Ok(Line::FileChecksum(_)) => damaged("Its file_checksum is not that of the file."),
            Ok(_) => damaged("The last line is no file_checksum."),
            Err(error) => damaged(error),
        });
    }

    let mut lines: Vec<&str> = above.split('\n').collect();
    // Every line has an end, so nothing comes after the last one.
    lines.pop();
    check_format(lines.first().copied().unwrap_or_default())?;
    // JSON would accept this at the end of a line, even when the checksum is right.
    if above.contains('\r') {
        return Err(damaged("A line does not end with a single line feed."));
    }
    let [_, label, setup, orders @ .., checksum] = lines.as_slice() else {
        return Err(damaged("Some lines are missing."));
    };
    let label = read_label(label)?;
    let Line::ReplayChecksum(replay_checksum) = serde_json::from_str(checksum).map_err(damaged)?
    else {
        return Err(damaged("The line before the last is no replay_checksum."));
    };
    Ok(IntactSave {
        label,
        replay_checksum,
        setup,
        orders: orders.to_vec(),
    })
}

impl IntactSave<'_> {
    /// Read how the battle started. Whether that makes sense is for the sim engine to say.
    pub(crate) fn read_setup(&self) -> Result<BattleSetup, Problem> {
        match serde_json::from_str(self.setup) {
            Ok(Line::BattleSetup(setup)) => Ok(setup.into_owned()),
            Ok(_) => Err(bad_setup("The third line is no battle_setup.")),
            Err(error) => Err(bad_setup(error)),
        }
    }

    /// Read every order, one after the other.
    pub(crate) fn read_orders(&self) -> impl Iterator<Item = Result<Order, Problem>> {
        (1..)
            .zip(&self.orders)
            .map(|(number, line)| match serde_json::from_str(line) {
                Ok(Line::Order(order)) => Ok(order.into_owned()),
                Ok(_) => Err(bad_order(number, "Its line holds something else.")),
                Err(error) => Err(bad_order(number, error)),
            })
    }
}

/// Read only what the list of saves shows. Nobody has checked whether any of it is true.
///
/// A save of another format has a problem and may have a label too.
pub(crate) fn read_start<File>(file: File) -> io::Result<(Option<Label>, Option<Problem>)>
where
    File: BufRead,
{
    let mut start = file.take(LONGEST_START);
    let (mut format, mut label) = (Vec::new(), Vec::new());
    start.read_until(b'\n', &mut format)?;
    start.read_until(b'\n', &mut label)?;
    let format = check_format(&String::from_utf8_lossy(&format));
    let label = read_label(&String::from_utf8_lossy(&label));
    Ok(match (format, label) {
        (Ok(()), Ok(label)) => (Some(label), None),
        (Ok(()), Err(problem)) => (None, Some(problem)),
        (Err(problem), label) => (label.ok(), Some(problem)),
    })
}

fn check_format(line: &str) -> Result<(), Problem> {
    let Line::Format(format) = serde_json::from_str(line).map_err(damaged)? else {
        return Err(damaged("The first line is no format."));
    };
    let message = match format {
        FORMAT => return Ok(()),
        0..FORMAT => {
            "This save was made by an older version of the game, and this version cannot open it."
        }
        _ => "This save was made by a newer version of the game. Update the game to open it.",
    };
    let detail = format!("It has format {format}, and this version reads {FORMAT}.");
    Err(Problem::new(ProblemKind::Format, message).with_detail(detail))
}

fn read_label(line: &str) -> Result<Label, Problem> {
    let Line::Label(label) = serde_json::from_str(line).map_err(damaged)? else {
        return Err(damaged("The second line is no label."));
    };
    if label.battle_id.get_version_num() == 4 {
        Ok(label)
    } else {
        Err(damaged("The battle_id is no UUIDv4."))
    }
}

pub(crate) fn damaged<Detail>(detail: Detail) -> Problem
where
    Detail: ToString,
{
    let message = "This save is damaged, or somebody changed it. It cannot be opened.";
    Problem::new(ProblemKind::File, message).with_detail(detail)
}

pub(crate) fn bad_setup<Detail>(detail: Detail) -> Problem
where
    Detail: ToString,
{
    let message = "The file of this save is intact, but the game cannot start the battle in it. \
                   That is a mistake in the game.";
    Problem::new(ProblemKind::Setup, message).with_detail(detail)
}

pub(crate) fn bad_order<Detail>(number: usize, detail: Detail) -> Problem
where
    Detail: fmt::Display,
{
    let message = "The file of this save is intact, but the game does not allow one of its orders \
                   any more. That is a mistake in the game.";
    let detail = format!("Order {number}: {detail}");
    Problem::new(ProblemKind::Replay, message).with_detail(detail)
}
