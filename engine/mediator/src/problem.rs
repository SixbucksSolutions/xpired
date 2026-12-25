//! What can go wrong, in words that a player understands.

use std::error::Error;
use std::fmt;

use serde::{Deserialize, Serialize};

/// Why the `SimMediator` could not do what she was asked for.
#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
pub struct Problem {
    /// What a program can decide by, such as whether to offer the player another save.
    pub kind: ProblemKind,
    /// What to tell the player, in whole sentences.
    pub message: String,
    /// What a developer wants to know, if there is more to say. A player does not need it.
    pub detail: Option<String>,
}

/// What kind of problem it is.
///
/// The first five are the questions that loading a save asks, in this order. The first one with the
/// wrong answer is the problem. In JSON, the names are written like `replay_checksum`.
#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
#[expect(
    clippy::module_name_repetitions,
    reason = "Every problem has a kind, and other things may have one too"
)]
pub enum ProblemKind {
    /// Is the file intact? If not, it is damaged, or somebody changed it.
    File,
    /// Can this sim engine open it? If not, another version of the game made it.
    Format,
    /// Can a battle start from its setup? If not, there is a mistake in the game. That goes for the
    /// next two as well, because the file is intact.
    Setup,
    /// Do the rules allow every order in it?
    Replay,
    /// Did the same things happen as when it was played?
    ReplayChecksum,
    /// There is a mistake in the game: the sim engine panicked, a bot gave an order that the rules do
    /// not allow, or no battle came out of a seed. An open battle in which it happens is closed.
    Crash,
    /// The rules do not allow this order right now. Nothing has changed.
    Refused,
    /// This is not the battle that is open. Nobody started or loaded it, or it was closed, which also
    /// happens when another one takes its place and after a crash.
    NotOpen,
    /// The open battle could not be saved, so closing it would lose a part of it. Nothing has changed.
    ///
    /// Ask the player. If it is fine to lose that part, call
    /// [`close_without_saving`](crate::mediator::SimMediator::close_without_saving), and then do the
    /// same again that had this problem.
    Unsaved,
    /// There is no such save, or it has fewer orders than somebody wanted to go back to.
    Missing,
    /// The system did not let the save or the folder be read. When something cannot be written, that
    /// is a notice and no problem.
    Disk,
    /// Whoever called made a mistake, such as leaving a team without a player.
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
