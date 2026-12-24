//! What one team knows, and nothing else.

use std::collections::{BTreeMap, BTreeSet};

use crate::map_data::Position;

/// What a team sees now, and what it remembers of tiles and enemies.
///
/// The team looks around after every change that can matter. When a battle ends because somebody
/// died, nobody looks around any more, so this can still hold what only the dead saw.
#[derive(Clone, Debug, Default)]
pub struct BattlefieldKnowledge {
    fog_of_war: FogOfWar,
    last_known: AdversaryLastKnownPositions,
}

#[derive(Clone, Debug, Default)]
struct FogOfWar {
    /// The tiles in view, in the order of their positions. It stays as it is until the team looks
    /// around again.
    sight: Vec<Position>,
    /// The living enemies in view.
    spotted: BTreeSet<u32>,
    /// When each tile went out of view, counted in events.
    last_seen: BTreeMap<Position, usize>,
}

#[derive(Clone, Debug, Default)]
struct AdversaryLastKnownPositions {
    tiles: BTreeMap<u32, Position>,
}

impl BattlefieldKnowledge {
    /// List the tiles that somebody on this team sees now, in the order of their positions.
    #[must_use]
    pub fn sight(&self) -> &[Position] {
        &self.fog_of_war.sight
    }

    #[must_use]
    pub fn sees(&self, tile: Position) -> bool {
        self.fog_of_war.sight.binary_search(&tile).is_ok()
    }

    /// Return the IDs of the living enemies that are in view now.
    #[must_use]
    pub const fn spotted(&self) -> &BTreeSet<u32> {
        &self.fog_of_war.spotted
    }

    /// Return where the team knows or believes each living enemy to be, by the ID of the enemy.
    ///
    /// Somebody out of view is where they were seen last, or where a shot or a blocked door gave
    /// them away, until the team sees that tile without them. If a building falls with that tile,
    /// it is where somebody would land who is alone there. An enemy that the team knows no place
    /// for is left out.
    #[must_use]
    pub const fn last_known(&self) -> &BTreeMap<u32, Position> {
        &self.last_known.tiles
    }

    /// Return when each tile went out of view: how many events the battle had by then.
    ///
    /// A tile that is in view again keeps its old number, and one that was never in view has none.
    #[must_use]
    pub const fn last_seen(&self) -> &BTreeMap<Position, usize> {
        &self.fog_of_war.last_seen
    }

    /// Take over what the team sees now, and return the tiles that it gained and those that it
    /// lost.
    ///
    /// - `now` MUST be in the order of the positions, with no tile twice, because `sees` and
    ///   `missing_from` rely on it.
    /// - `time` is how many events the battle has had.
    pub(super) fn look(&mut self, now: Vec<Position>, time: usize) -> [Vec<Position>; 2] {
        let fog = &mut self.fog_of_war;
        if now == fog.sight {
            return [Vec::new(), Vec::new()];
        }
        let gained = missing_from(&fog.sight, &now);
        let lost = missing_from(&now, &fog.sight);
        fog.last_seen.extend(lost.iter().map(|&tile| (tile, time)));
        fog.sight = now;
        [gained, lost]
    }

    pub(super) fn locate(&mut self, enemy: u32, at: Position) {
        self.last_known.tiles.insert(enemy, at);
    }

    /// Take note that an enemy is in view, and say whether that is new.
    pub(super) fn spot(&mut self, enemy: u32) -> bool {
        self.fog_of_war.spotted.insert(enemy)
    }

    /// Take note that an enemy is not in view, and say whether that is new.
    pub(super) fn lose(&mut self, enemy: u32) -> bool {
        // The team remembers where it last knew of the enemy. If it sees that tile now, the enemy
        // is not there any more and could be anywhere, so the memory goes.
        let last = self.last_known.tiles.get(&enemy);
        if last.is_some_and(|&last| self.sees(last)) {
            self.last_known.tiles.remove(&enemy);
        }
        self.fog_of_war.spotted.remove(&enemy)
    }

    /// Forget an enemy who is dead.
    pub(super) fn forget(&mut self, enemy: u32) {
        self.fog_of_war.spotted.remove(&enemy);
        self.last_known.tiles.remove(&enemy);
    }

    /// Move what the team remembers of enemies. `place` gives the new tile for an old one, or
    /// `None` when it stays the same.
    pub(super) fn relocate<Place>(&mut self, place: Place)
    where
        Place: Fn(Position) -> Option<Position>,
    {
        for tile in self.last_known.tiles.values_mut() {
            *tile = place(*tile).unwrap_or(*tile);
        }
    }
}

/// List what is in `tiles` and not in `other`. Both have to be sorted.
///
/// It works like the merge in merge sort: two fingers move through the two lists, and neither ever
/// goes back. For each tile, the finger in `other` moves past everything smaller. If it then points
/// at the same tile, that one is not missing. So it takes one walk through both lists, and no
/// search for each tile.
fn missing_from(other: &[Position], tiles: &[Position]) -> Vec<Position> {
    let mut others = other.iter().peekable();
    let is_missing = |tile: &&Position| {
        while others.next_if(|known| known < tile).is_some() {}
        others.next_if_eq(tile).is_none()
    };
    tiles.iter().filter(is_missing).copied().collect()
}
