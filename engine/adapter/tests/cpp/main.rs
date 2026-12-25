//! Plays battles through the Adapter with a program in C++, which is `game.cpp`.
//!
//! The tests build that program, start it, and talk to it through its input and output. So every call goes
//! the whole way that it goes in a game: from C++ to the Adapter, to the `SimMediator`, and back. On Linux,
//! `AddressSanitizer` watches the program, and stops it when it uses memory that is not its own or forgets to
//! give some back.

#![expect(
    clippy::indexing_slicing,
    clippy::panic_in_result_fn,
    clippy::shadow_unrelated,
    reason = "What JSON does not have is `null` and no panic, and a test has to stop when something is wrong"
)]

use std::error::Error;

mod battles;
#[expect(
    dead_code,
    clippy::missing_assert_message,
    reason = "It belongs to the tests of the sim engine, and they use the rest"
)]
#[path = "../../../tests/rules/helpers.rs"]
mod engine_helpers;
mod examples;
#[path = "../../../mediator/tests/battles/folder.rs"]
mod folder;
mod game;
mod memory;
mod mistakes;
#[cfg(target_os = "linux")]
mod notices;
mod panics;

type Tested = Result<(), Box<dyn Error>>;
