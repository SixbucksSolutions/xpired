//! The `SimMediator` with real files.

#![expect(
    clippy::indexing_slicing,
    clippy::panic_in_result_fn,
    clippy::shadow_unrelated,
    reason = "A test reads best with plain names, and has to stop when something is wrong"
)]

use std::error::Error;

mod changed_saves;
#[expect(
    dead_code,
    clippy::missing_assert_message,
    reason = "It belongs to the tests of the sim engine, and they use the rest"
)]
#[path = "../../../tests/rules/helpers.rs"]
mod engine_helpers;
mod files;
mod folder;
mod helpers;
mod playing;
mod saved_battles;
mod saving;
mod seeds;

type Tested = Result<(), Box<dyn Error>>;
