//! What the package says there is to draw, compared with what is true in the sim engine.

#![expect(
    clippy::panic_in_result_fn,
    clippy::shadow_unrelated,
    reason = "A test reads best with plain names, and has to stop when something is wrong"
)]

use std::error::Error;

mod battles;
mod clicks;
mod compare;
#[expect(
    dead_code,
    clippy::missing_assert_message,
    reason = "It belongs to the tests of the sim engine, and they use the rest"
)]
#[path = "../../../tests/rules/helpers.rs"]
mod helpers;
mod secrets;
mod shown;
mod texts;
mod truth;
mod written;

type Tested = Result<(), Box<dyn Error>>;
