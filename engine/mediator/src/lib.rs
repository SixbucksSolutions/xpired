//! The `SimMediator`: a game calls her, and she calls the sim engine.
//!
//! She starts battles, runs the turns, lets the bots play, saves and loads, and writes the logs. The
//! sim engine decides what happens, and it opens no files and reads no clock. That is done here.
//!
//! # How a game uses her
//!
//! 1. Make one [`SimMediator`](mediator::SimMediator) with
//!    [`new`](mediator::SimMediator::new), and tell her in which folder the saves are.
//! 2. Begin a battle with [`start_random`](mediator::SimMediator::start_random), or go on with a
//!    saved one with [`load`](mediator::SimMediator::load). Both ask who plays which team, and
//!    [`person_against_bot`](players::person_against_bot) is the usual answer. Both return the ID of
//!    the battle, which every later call needs.
//! 3. Call [`update`](mediator::SimMediator::update) with 0 to get everything that the player's team
//!    knows so far, and what each of its units can do now. Draw that.
//! 4. When the player decides something, call [`order`](mediator::SimMediator::order). The answer has
//!    what the team learned from it and what its units can do next. After the order that ends the
//!    player's turn, the bots have had theirs too, and the player is next.
//! 5. Go on until `is_over` is true. Then call [`close`](mediator::SimMediator::close).
//!
//! Nobody has to save. She does it after every order of a person.
//!
//! # What she gives out
//!
//! It is plain data that can be written as JSON. Nothing in it refers to the inside of a battle,
//! because a program in another language may be the one that asks. A team gets only what it knows, so
//! a game can show all of it. The files on the disk are different: a save and a log have everything.
//!
//! # What can go wrong
//!
//! A [`Problem`](problem::Problem) says that she did not do what she was asked for, and has a text
//! for the player. A disk that is full is no `Problem`, because the battle can go on without a save.
//! It is in the `notices` of the next answer, and the game has to show those too.
//!
//! # Where to read on
//!
//! - `docs/glossary.md#the-basics` explains our words, such as setup, event and seed.
//! - `docs/architecture.md#what-happens-on-every-order` shows with a picture who calls whom.
//! - `docs/architecture.md#what-a-save-holds` goes through a save line by line.
//! - `docs/rules.md` has the rules of a battle.
//!
//! # How to read these pages without knowing Rust
//!
//! - `Result<Opened, Problem>` is one of the two: an `Opened` when it worked, or a `Problem`.
//! - `Option<Label>` is a `Label` or nothing. Nothing is called `None`, and `null` in JSON.
//! - `Vec<Event>` is a list of events.
//! - `Uuid` is the ID of a battle, such as `0b5e2f6c-8a41-4a1d-9d0e-3c7b6f1a2e94`.
//! - `u32`, `i64` and `usize` are whole numbers. Those that start with `u` are never negative.
//! - `&mut self` stands in front of what can change her, and `&self` in front of what only looks.
//!
//! MUST and MUST NOT in these pages are meant as in [BCP 14](https://www.rfc-editor.org/bcp/bcp14).

pub mod checksum;
mod crash;
pub mod log;
pub mod mediator;
mod open_battle;
pub mod players;
pub mod problem;
mod replay;
pub mod save_file;
