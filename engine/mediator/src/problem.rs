//! What can go wrong, in words that a player understands.

use std::error::Error;
use std::fmt;

use serde::Serialize;

/// Why the `SimMediator` could not do what she was asked for.
#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
pub struct Problem {
    pub kind: ProblemKind,
    /// What to tell the player.
    pub message: String,
    /// What a developer wants to know, if there is more to say.
    pub detail: Option<String>,
}

/// The first five are the questions that loading a save asks, in this order.
#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
#[expect(
    clippy::module_name_repetitions,
    reason = "Every problem has a kind, and other things may have one too"
)]
pub enum ProblemKind {
    /// Is the file intact? If not, the file is to blame.
    File,
    /// Can this sim engine open it? If not, it belongs to another version.
    Format,
    /// Does its setup make sense? From here on, the file is intact, and the game is to blame.
    Setup,
    /// Is every order allowed?
    Replay,
    /// Did it come out the same?
    ReplayChecksum,
    /// The sim engine panicked, or a bot broke the rules. The game is to blame.
    Crash,
    /// The rules do not allow this order right now. Nothing has changed.
    Refused,
    /// Nobody started or loaded this battle, or it was thrown away after a crash.
    NotOpen,
    /// There is no such save, or it has fewer orders.
    Missing,
    /// The disk refused.
    Disk,
    /// The caller asked for something that makes no sense, such as a team without a player.
    Mistake,
}

impl Problem {
    pub(crate) fn new<Message>(kind: ProblemKind, message: Message) -> Self
    where
        Message: Into<String>,
    {
        Self {
            kind,
            message: message.into(),
            detail: None,
        }
    }

    #[expect(
        clippy::needless_pass_by_value,
        reason = "It is short to use with `map_err` like this"
    )]
    pub(crate) fn with_detail<Detail>(self, detail: Detail) -> Self
    where
        Detail: ToString,
    {
        Self {
            detail: Some(detail.to_string()),
            ..self
        }
    }
}

impl fmt::Display for Problem {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(&self.message)
    }
}

impl Error for Problem {}
