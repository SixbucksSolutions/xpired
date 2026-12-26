//! Prints in which functions the time goes when a battle is played again.
//!
//! ```text
//! cargo run --profile profiling --example profile
//! cargo run --profile profiling --example profile -- tests/recordings/rough-119.jsonl
//! ```
//!
//! Without a recording, two bots play a battle first, and that one is played again.
//! `docs/speed.md#where-the-time-goes` says how to read the result.

use std::error::Error;

#[cfg(target_os = "linux")]
mod linux;

#[cfg(target_os = "linux")]
fn main() -> Result<(), Box<dyn Error>> {
    linux::main()
}

// Everybody builds all examples, also on Windows, where pprof does not compile.
#[cfg(not(target_os = "linux"))]
fn main() -> Result<(), Box<dyn Error>> {
    Err("This program works only on Linux.".into())
}
