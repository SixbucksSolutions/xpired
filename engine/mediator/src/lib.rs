//! The `SimMediator`: a game calls her, and she calls the sim engine.
//!
//! She starts battles, runs the turns, lets the bots play, saves and loads, and writes the logs. At
//! any time, one battle is open, or none is. The sim engine decides what happens, and it opens no files and reads no clock. That is done here.
//!
//! # How a game uses her
//!
//! 1. Make one [`SimMediator`](mediator::SimMediator) with
//!    [`new`](mediator::SimMediator::new), and tell her in which folder the saves are.
//! 2. Begin a battle with [`start_random`](mediator::SimMediator::start_random), or go on with a
//!    saved one with [`load`](mediator::SimMediator::load). Both ask who plays which team, and
//!    [`person_against_bot`](players::person_against_bot) is the usual answer. Both return the ID of
//!    the battle, which every later call needs. The battle that was open before is closed.
//! 3. Call [`update`](mediator::SimMediator::update) with 0 to get everything that the player's team
//!    knows so far, and what each of its units can do now. Draw that.
//! 4. When the player decides something, call [`order`](mediator::SimMediator::order). The answer has
//!    what the team learned from it and what its units can do next. After the order that ends the
//!    player's turn, the bots have had theirs too, and the player is next.
//! 5. Go on until `is_over` is true, or until the player wants another battle, and begin again with
//!    step 2. Call [`close`](mediator::SimMediator::close) before the game ends.
//!
//! Nobody has to save. She does it after every order of a person.
//!
//! # When a battle cannot be saved
//!
//! The disk can be full, for example. The battle goes on, and the player is told. But as soon as
//! another battle would take its place, a part of it would be lost. So starting, loading and closing
//! have [`ProblemKind::Unsaved`](problem::ProblemKind::Unsaved) as their answer then, and nothing has
//! changed. The game asks the player, and says so only if that is fine:
//!
//! ```no_run
//! use xpired_mediator::mediator::SimMediator;
//! use xpired_mediator::players::person_against_bot;
//! use xpired_mediator::problem::{Problem, ProblemKind};
//!
//! /// Here, your game shows the text and two buttons.
//! fn is_fine_for_the_player(text: &str) -> bool {
//!     println!("{text}");
//!     false
//! }
//!
//! fn main() -> Result<(), Problem> {
//!     let mut mediator = SimMediator::new("saves", "my-game 0.1.0");
//!     let first = mediator.start_random(person_against_bot())?;
//!     // Here, somebody plays the first battle for a while, and then wants a new one.
//!     let mut second = mediator.start_random(person_against_bot());
//!     if let Err(problem) = &second
//!         && problem.kind == ProblemKind::Unsaved
//!         && is_fine_for_the_player(&problem.message)
//!     {
//!         mediator.close_without_saving(first.battle_id)?;
//!         second = mediator.start_random(person_against_bot());
//!     }
//!     let second = second?;
//!     mediator.close(second.battle_id)
//! }
//! ```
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
//! When the sim engine panics, that is a `Problem` too, and the program goes on. The log of the battle
//! then has where in the code it was. Two things about that are up to the program:
//!
//! - **Its panic hook.** That is a function that Rust calls at the start of every panic, and there is
//!   one for the whole program. The first time that she asks the sim engine for something, she adds
//!   hers, which calls the one from before. A program with a hook of its own SHOULD set it earlier.
//!   One that sets it later SHOULD call the hook that it gets from `std::panic::take_hook`, or the log
//!   says only that there was a crash, and not where.
//! - **How it is built.** `debug` and `trim-paths` in its own `Cargo.toml` decide whether the log has
//!   the lines of the code, and whether it has the folders of whoever built it. `engine/Cargo.toml`
//!   shows how to set them. On Windows, the names and lines are in files that end in `.pdb`, and the
//!   log has them only when those are beside the program.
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
pub mod crash;
pub mod log;
pub mod mediator;
mod open_battle;
pub mod players;
pub mod problem;
mod replay;
pub mod save_file;
