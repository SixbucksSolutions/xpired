//! The sim engine of Xpired: it decides what happens in a battle.
//!
//! A game does not call it directly. It calls the `SimMediator` in `engine/mediator`, who also runs
//! the turns, saves and loads. What a game gets from her is made of types from here:
//!
//! - [`events`] has the orders that a game gives, and the events that tell it what happened.
//! - [`choices`] has what a unit can do now, such as where it can go and whom it can hit.
//! - [`map_data`] and [`rules`] describe the map and the numbers of the rules.
//! - [`seed`] has the number from which a whole battle grows.
//!
//! A program that needs no saves, such as a test, starts with [`scenario::new_battle`] and
//! [`battle::Battle`].
//!
//! # Which rules it follows
//!
//! `docs/rules.md` has the rules of a battle, and decides who is right. The sim engine in Python,
//! in `src/xpired`, follows them too, and checks this one: `tests/compare_engines.py` compares
//! their answers about maps, `tests/compare_maps.py` the maps they make, and
//! `tests/compare_fights.py` the battles they play.
//! `docs/adr/0003-python-engine-as-witness.md` says why there are two. When they disagree, follow
//! `docs/adr/0003-python-engine-as-witness.md#when-they-disagree`.
//!
//! # Where to read on
//!
//! - `docs/glossary.md` explains the words that mean something special here, such as support or level.
//! - `docs/architecture.md` has pictures of what happens on an order, and of what is inside a battle.
//! - `docs/adr/0007-rust-for-the-wave-2-engine.md` says what a sim engine may not do, and why. It also
//!   lists the libraries that we looked at and did not take, each with the reason.
//! - `docs/speed.md` says where the time goes, what made it faster and what did not.
//!
//! # What has to stay true
//!
//! MUST and MUST NOT in these pages are meant as in [BCP 14](https://www.rfc-editor.org/bcp/bcp14).
//!
//! The same setup and orders MUST give the same events on every computer. So everything uses whole
//! numbers, and nothing but the setup, its seed and the orders may decide how a battle goes.
//! `clippy.toml` lists what that rules out, such as files, clocks and hash maps (ADR0007). Only this
//! library turns on the two lints that read the list.
//!
//! A map is checked when it is loaded, and the limits in [`battle::terrain_grid`] and [`rules`] keep
//! every later sum far from overflowing.

#![deny(clippy::disallowed_methods, clippy::disallowed_types)]

pub mod battle;
pub mod bots;
pub mod choices;
pub mod cover;
pub mod data;
pub mod drawing;
pub mod errors;
pub mod events;
pub mod explosions;
pub mod land;
pub mod map_data;
pub mod paths;
pub mod recordings;
pub mod rules;
pub mod scenario;
pub mod seed;
pub mod seeded_random;
pub mod shots;
pub mod sight;
pub mod terrain;
pub mod to_map;
