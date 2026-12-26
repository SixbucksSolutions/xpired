//! What there is to draw for one team, what to tell its player, and which order a click means.
//!
//! The sim engine does not know how a battle looks, and a UI subsystem such as Unreal Engine 5 should
//! not have to work out what an event means. This is in between. It gets the events that a team has
//! learned, and makes a [`Scene`](things::Scene) out of them: where every tile, wall, unit and marker is, and how
//! high. `docs/glossary.md#scene` has the word.
//!
//! - [`scene_after`](showing::scene_after) is the whole scene after some events.
//! - [`changes_since`](showing::changes_since) says for every later event what it changes and
//!   where it happens, with a text for the player.
//! - [`order_for`](click::order_for) says which order a click means.
//!
//! # What it never does
//!
//! - **It decides no rule.** What happened is in the events, and what is allowed is in the
//!   [`UnitChoices`](xpired_engine::choices::UnitChoices). What protects somebody comes from
//!   [`cover_around`](xpired_engine::cover::cover_around).
//! - **It gives nothing away.** It takes only what a team has learned. The two events that no team ever
//!   gets, because they give away more, make it panic.
//! - **It remembers nothing.** Every call goes through all events from the first one on. So nothing can be
//!   out of date after somebody has loaded a battle or gone back in it.

pub mod click;
mod positions;
pub mod showing;
mod story;
mod texts;
pub mod things;
