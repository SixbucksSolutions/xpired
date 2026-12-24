//! Who plays which team.

use std::collections::BTreeMap;

use serde::{Deserialize, Serialize};
use xpired_engine::bots::{CAREFUL, HUNTER, Temper};
use xpired_engine::events::TeamId;

/// Who gives the orders of a team. In JSON, it is `person`, `careful_bot` or `hunter_bot`.
#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum Player {
    /// Somebody who plays the game. Nothing happens until their order comes.
    Person,
    /// A bot that avoids tiles where it is easy to hit. While it sees nobody, most of its units move
    /// once in a turn and then go on overwatch.
    CarefulBot,
    /// A bot that cares half as much about being hit. While it sees nobody, most of its units use all
    /// of their actions to close in.
    HunterBot,
}

/// Who plays which team: a table with one player for each team. Every team in the battle needs one.
pub type Players = BTreeMap<TeamId, Player>;

impl Player {
    /// Return how a bot behaves. A person decides alone.
    pub(crate) const fn temper(self) -> Option<Temper> {
        match self {
            Self::Person => None,
            Self::CarefulBot => Some(CAREFUL),
            Self::HunterBot => Some(HUNTER),
        }
    }
}

/// The usual way to play: a person has the soldiers, and a [`Player::HunterBot`] has the aliens.
#[must_use]
pub fn person_against_bot() -> Players {
    let (soldiers, aliens) = (TeamId::Soldiers, TeamId::Aliens);
    [(soldiers, Player::Person), (aliens, Player::HunterBot)].into()
}

/// Nobody has to do anything: a [`Player::CarefulBot`] has the soldiers, and a
/// [`Player::HunterBot`] has the aliens.
///
/// With these players, a battle is over as soon as it was started or loaded.
#[must_use]
pub fn only_bots() -> Players {
    let (soldiers, aliens) = (TeamId::Soldiers, TeamId::Aliens);
    [(soldiers, Player::CarefulBot), (aliens, Player::HunterBot)].into()
}
