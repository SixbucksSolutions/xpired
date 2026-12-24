//! The rules of Xpired, for speed.
//!
//! The Python engine in `src/xpired` answers the same questions. `tests/compare_engines.py` checks
//! that both give the same answers about maps, `tests/compare_maps.py` that they make the same maps
//! and `tests/compare_fights.py` that they play the same battles. The written rules in `docs/adr`
//! decide who is right.
//!
//! Everything uses whole numbers. A map is checked when it is loaded, and the limits in
//! [`battle::terrain_grid`] and [`rules`] keep every later sum far from overflowing.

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
pub mod random_numbers;
pub mod recordings;
pub mod rules;
pub mod scenario;
pub mod seeded_random;
pub mod shots;
pub mod sight;
pub mod terrain;
pub mod to_map;
