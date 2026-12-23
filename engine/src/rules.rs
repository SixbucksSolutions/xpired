//! The numbers of the rules, which belong to a battle and not to the engine.

use serde::Deserialize;

/// The rules that movement and sight need.
///
/// A battle saves a longer list. Its other numbers are ignored until the rules that read them are
/// here too.
#[derive(Clone, Copy, Debug, Deserialize)]
pub struct Rules {
    /// What a step to the next tile costs.
    pub step_cost: u32,
    pub diagonal_cost: u32,
    /// Takes the place of `step_cost` over something people can cross, or up or down a high step.
    pub vault_cost: u32,
    /// People walk from one surface to the next as long as they meet within this height.
    pub easy_step: i32,
    /// The most that two surfaces can be apart. Nobody gets across a higher step.
    pub highest_step: i32,
    /// How far everybody's eyes are above the middle of their tile.
    pub eye_height: i32,
    /// How far up something has to block sight for people to lean around it.
    pub lean_height: i32,
    /// How far up the rubble of a building blocks sight.
    pub rubble_height: i32,
}
