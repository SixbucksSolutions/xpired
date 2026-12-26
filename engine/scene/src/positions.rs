//! Where on the map an event happens, so that a camera can go there.
//!
//! A position comes only from the event, as the team has got it, or from the scene of that team. So it says
//! nothing that the team does not know.

use std::cmp::Reverse;
use std::iter;

use xpired_engine::events::Event;
use xpired_engine::map_data::Position;

use crate::story::{Story, refuse, sides_of};
use crate::things::{Building, Obstacle};

impl Story {
    /// Return the positions for [`Change::r#where`](crate::showing::Change::r#where).
    ///
    /// This has to be asked before the story goes on. After that, a wall that breaks and an enemy who goes
    /// out of view are not in the scene any more.
    ///
    /// This names every kind of event, and MUST NOT get a `_` for the others. So nobody can add one without
    /// deciding where a player wants to look.
    pub(crate) fn where_happens(&self, event: &Event) -> Vec<Position> {
        let (first, second) = match event {
            Event::TeamBriefed(_)
            | Event::TurnStarted { .. }
            | Event::OrderGiven { .. }
            | Event::SightChanged { .. }
            | Event::BattleEnded { .. } => (None, None),
            Event::UnitMoved { to, .. } => (Some(*to), None),
            Event::EnemySighted { unit, .. } => (Some(unit.position), None),
            Event::UnitRevealed { at, .. } => (Some(*at), None),
            Event::UnitLost { unit, .. }
            | Event::UnitDamaged { unit, .. }
            | Event::UnitKilled { unit, .. }
            | Event::OverwatchSet { unit }
            | Event::Reloaded { unit } => (self.position_of(*unit), None),
            // When the team does not see who fired, `start` is where the shot comes into its view
            // (docs/rules.md#a-shot-from-out-of-view).
            Event::ShotFired {
                unit,
                target,
                start,
                end,
                ..
            } => (
                self.position_of(*unit).or(Some(*start)),
                self.position_of(*target).or(Some(*end)),
            ),
            // The event does not say from where an unseen unit threw it, and so this does not either.
            Event::GrenadeExploded { unit, at, .. } => (self.position_of(*unit), Some(*at)),
            Event::ObstacleDamaged { obstacle, .. } => (self.tile_at(*obstacle), None),
            // Whoever uses a door stands beside it. So the door is enough, and it is the same whether or not
            // the team sees them.
            Event::DoorUsed { door, .. } | Event::DoorBlocked { door, .. } => {
                (self.tile_at(*door), None)
            }
            Event::BuildingWeakened { building, .. }
            | Event::BuildingCollapsed { building, .. } => {
                let building = self.scene.buildings.get(building);
                (building.and_then(middle_of_ground_floor), None)
            }
            Event::BattleStarted(_) | Event::UnitSpotted { .. } => refuse(),
        };
        let mut positions: Vec<Position> = first.into_iter().chain(second).collect();
        // Somebody can throw a grenade at their own feet.
        positions.dedup();
        positions
    }

    /// Return where somebody is, or `None` when the team does not see them.
    fn position_of(&self, unit: u32) -> Option<Position> {
        self.scene.units.get(&unit).map(|unit| unit.at)
    }

    /// Return the tile where an obstacle stands, or one of the two beside its edge.
    ///
    /// A wall can stand at the end of the map or beside a hole in a floor, with a tile on one side only. When
    /// there is none on its level, the next one below counts. It is `None` when there is not even ground.
    fn tile_at(&self, obstacle: u32) -> Option<Position> {
        let Obstacle { edge, tiles, .. } = self.scene.obstacles.get(&obstacle)?;
        let ground = self.ground.as_ref()?;
        let beside_edge = edge.map(sides_of).into_iter().flatten();
        let places = iter::chain(beside_edge, middle_of(tiles));
        let there = places.filter_map(|at| Some(ground.resting_place(at)?.at));
        there.min_by_key(|at| Reverse(at.level))
    }
}

fn middle_of_ground_floor(building: &Building) -> Option<Position> {
    let tiles = building.tiles.iter();
    let lowest = tiles.clone().map(|at| at.level).min()?;
    let floor: Vec<Position> = tiles.filter(|at| at.level == lowest).copied().collect();
    middle_of(&floor)
}

/// Return the one of these tiles that is nearest to all of them together. The middle of a building in the
/// shape of an L can be outside of it, and this never is.
fn middle_of(tiles: &[Position]) -> Option<Position> {
    let away = |at: &&Position| -> u64 { tiles.iter().map(|&to| at.distance_squared(to)).sum() };
    tiles.iter().min_by_key(away).copied()
}
