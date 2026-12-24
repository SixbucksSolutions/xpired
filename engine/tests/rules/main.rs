//! Every rule of a battle, on small maps that a person can check.

#![expect(
    clippy::indexing_slicing,
    clippy::shadow_unrelated,
    clippy::unreachable,
    reason = "A test reads best with plain names, and has to stop when its own setup is wrong"
)]

mod bots;
mod choices;
mod collapse;
mod cover;
mod dice;
mod doors;
mod glass;
mod grenades;
mod helpers;
mod knowledge;
mod maps;
mod numbers;
mod overwatch;
mod paths;
mod recordings;
mod saved_battles;
mod secrets;
mod setups;
mod shots;
mod sight;
mod throws;
mod turns;
mod views;
mod weapons;
