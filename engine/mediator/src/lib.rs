//! The `SimMediator`: whoever wants something from the sim engine goes through her.
//!
//! She starts battles, runs the turns, lets the bots play, saves and loads, and writes the logs. The
//! sim engine decides what happens, and it opens no files and reads no clock. That is done here.
//!
//! What she gives out is plain data that can be written as JSON. Nothing in it refers to the
//! inside of a battle, because a program in another language may be the one that asks.

pub mod checksum;
mod crash;
pub mod log;
pub mod mediator;
mod open_battle;
pub mod players;
pub mod problem;
mod replay;
pub mod save_file;
