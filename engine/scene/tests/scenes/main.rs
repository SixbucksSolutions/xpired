//! What the package says there is to draw, compared with what is true in the sim engine.

#![expect(
    clippy::indexing_slicing,
    clippy::panic_in_result_fn,
    clippy::shadow_unrelated,
    clippy::wildcard_enum_match_arm,
    reason = "A test has to stop when something is wrong, and most events do not matter to most of them"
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
mod in_view;
mod positions;
mod secrets;
mod shown;
mod texts;
mod truth;
mod written;

type Tested = Result<(), Box<dyn Error>>;
