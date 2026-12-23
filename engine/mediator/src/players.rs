//! Who plays which team.

use std::collections::BTreeMap;

use serde::{Deserialize, Serialize};
use xpired_engine::bots::{CAREFUL, HUNTER, Temper};
use xpired_engine::events::TeamId;

/// Who gives the orders of a team.
#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum Player {
    Person,
    /// A bot that stays in cover and waits for a good shot.
    CarefulBot,
    /// A bot that closes in.
    HunterBot,
}

/// Who plays which team. Every team in the battle needs a player.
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

/// The usual way to play: a person has the soldiers, and a bot hunts them with the aliens.
#[must_use]
pub fn person_against_bot() -> Players {
    let (soldiers, aliens) = (TeamId::Soldiers, TeamId::Aliens);
    [(soldiers, Player::Person), (aliens, Player::HunterBot)].into()
}

/// Bots play the battle to its end, with careful soldiers against aliens that hunt them.
#[must_use]
pub fn only_bots() -> Players {
    let (soldiers, aliens) = (TeamId::Soldiers, TeamId::Aliens);
    [(soldiers, Player::CarefulBot), (aliens, Player::HunterBot)].into()
}
