//! What is wrong with what the engine was given.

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

/// Return an error with this message unless something is true.
pub(crate) fn check(is_fine: bool, message: impl FnOnce() -> String) -> Result<(), BadMapError> {
    if is_fine {
        Ok(())
    } else {
        Err(BadMapError(message()))
    }
}
