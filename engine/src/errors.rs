//! What the sim engine says when it cannot use what it was given.
//!
//! Each error has a text for a person, which `to_string` returns.

use std::error::Error;
use std::fmt;

/// What is wrong with a map or its rules.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct BadMapError(String);

impl fmt::Display for BadMapError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(&self.0)
    }
}

impl Error for BadMapError {}

/// What is wrong with the setup of a battle: its map, its rules, its units or its number of turns.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct BadSetupError(String);

impl fmt::Display for BadSetupError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(&self.0)
    }
}

impl Error for BadSetupError {}

impl From<String> for BadSetupError {
    fn from(message: String) -> Self {
        Self(message)
    }
}

impl From<BadMapError> for BadSetupError {
    fn from(error: BadMapError) -> Self {
        Self(error.0)
    }
}

/// A text is not a seed. The error does not repeat the text.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct BadSeedError;

impl fmt::Display for BadSeedError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(
            "A seed is a whole number from 0 to 2^256 - 1, without anything but its digits.",
        )
    }
}

impl Error for BadSeedError {}

/// Why the rules do not allow an order right now.
///
/// The text about a shot can name an enemy that nobody on the team sees. The `SimMediator` refuses
/// such a shot first, with a text of her own.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct IllegalOrderError(String);

impl fmt::Display for IllegalOrderError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(&self.0)
    }
}

impl Error for IllegalOrderError {}

impl From<String> for IllegalOrderError {
    fn from(message: String) -> Self {
        Self(message)
    }
}

/// Return an error unless `is_fine`. `message` is a closure, so that its text is put together only
/// when something is wrong, and not for every tile that is fine.
pub(crate) fn check<Message>(is_fine: bool, message: Message) -> Result<(), BadMapError>
where
    Message: FnOnce() -> String,
{
    if is_fine {
        Ok(())
    } else {
        Err(BadMapError(message()))
    }
}
