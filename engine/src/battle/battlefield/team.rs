//! One of the teams that fight each other.

use std::collections::BTreeMap;

use crate::battle::battlefield_knowledge::BattlefieldKnowledge;
use crate::events::TeamId;

use super::unit::{Fallen, Unit};

/// Who is on a team, and what the team knows. The other teams are not told any of it.
#[derive(Clone, Debug)]
pub(super) struct Team {
    pub id: TeamId,
    /// Everybody who is alive, by ID.
    pub units: BTreeMap<u32, Unit>,
    /// Everybody who died, by ID.
    pub fallen: BTreeMap<u32, Fallen>,
    pub knowledge: BattlefieldKnowledge,
}

impl Team {
    pub(super) fn new(id: TeamId) -> Self {
        Self {
            id,
            units: BTreeMap::new(),
            fallen: BTreeMap::new(),
            knowledge: BattlefieldKnowledge::default(),
        }
    }

    /// Say whether somebody is on this team, alive or dead.
    pub(super) fn has(&self, unit: u32) -> bool {
        self.units.contains_key(&unit) || self.fallen.contains_key(&unit)
    }
}
