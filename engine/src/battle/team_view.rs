//! Everything that one team can base a decision on.

use std::collections::BTreeSet;

use crate::events::{TeamId, Weapon};
use crate::map_data::Position;
use crate::shots::Shooter;

use super::battlefield_knowledge::BattlefieldKnowledge;
use super::terrain_grid::TerrainGrid;
use super::unit::Unit;

/// An enemy that somebody sees. Its ammunition and what it has thrown are not to be seen.
#[derive(Clone, Copy, Debug)]
pub struct Enemy<'battle> {
    unit: &'battle Unit,
}

impl<'battle> Enemy<'battle> {
    #[must_use]
    pub const fn id(self) -> u32 {
        self.unit.id()
    }

    #[must_use]
    pub const fn position(self) -> Position {
        self.unit.position()
    }

    #[must_use]
    pub const fn hp(self) -> i32 {
        self.unit.hp()
    }

    #[must_use]
    pub const fn is_on_overwatch(self) -> bool {
        self.unit.is_on_overwatch()
    }

    #[must_use]
    pub const fn weapon(self) -> &'battle Weapon {
        &self.unit.setup().weapon
    }

    #[must_use]
    pub const fn shooter(self) -> Shooter<'battle> {
        self.unit.shooter()
    }
}

/// Everything that one team can base a decision on.
///
/// A bot gets this and nothing else. It holds the team's own units and the enemies in view, and
/// nothing in it leads to anybody else. Both teams know the map and which buildings are about to
/// fall. This does not compile, because the battle and its units are out of reach:
///
/// ```compile_fail,E0616
/// fn peek(view: &xpired_engine::battle::team_view::TeamView<'_>) -> usize {
///     view.enemies()[0].unit.ammo() as usize
/// }
/// ```
#[derive(Clone, Debug)]
pub struct TeamView<'battle> {
    team: TeamId,
    turn: u32,
    grid: &'battle TerrainGrid,
    knowledge: &'battle BattlefieldKnowledge,
    squad: Vec<&'battle Unit>,
    enemies: Vec<Enemy<'battle>>,
    unsafe_tiles: BTreeSet<Position>,
    starts: Vec<Position>,
}

impl<'battle> TeamView<'battle> {
    /// Pick what a team knows from all the units, which come in the order of their IDs.
    pub(super) fn new<Units>(
        team: TeamId,
        turn: u32,
        grid: &'battle TerrainGrid,
        knowledge: &'battle BattlefieldKnowledge,
        units: Units,
        unsafe_tiles: BTreeSet<Position>,
    ) -> Self
    where
        Units: Iterator<Item = &'battle Unit>,
    {
        let (mut own, others): (Vec<&Unit>, Vec<&Unit>) =
            units.partition(|unit| unit.team() == team);
        let starts = own.iter().map(|unit| unit.setup().position).collect();
        own.retain(|unit| unit.is_alive());
        let in_view = |unit: &&Unit| unit.is_alive() && knowledge.spotted().contains(&unit.id());
        Self {
            team,
            turn,
            grid,
            knowledge,
            squad: own,
            enemies: others
                .into_iter()
                .filter(in_view)
                .map(|unit| Enemy { unit })
                .collect(),
            unsafe_tiles,
            starts,
        }
    }

    #[must_use]
    pub const fn team(&self) -> TeamId {
        self.team
    }

    #[must_use]
    pub const fn turn(&self) -> u32 {
        self.turn
    }

    #[must_use]
    pub const fn grid(&self) -> &'battle TerrainGrid {
        self.grid
    }

    #[must_use]
    pub const fn knowledge(&self) -> &'battle BattlefieldKnowledge {
        self.knowledge
    }

    /// List the team's own living units, in the order of their IDs.
    #[must_use]
    pub fn squad(&self) -> &[&'battle Unit] {
        &self.squad
    }

    /// List the enemies in view, in the order of their IDs.
    #[must_use]
    pub fn enemies(&self) -> &[Enemy<'battle>] {
        &self.enemies
    }

    /// Return the tiles of every building that is about to collapse, also those on its roof.
    #[must_use]
    pub const fn unsafe_tiles(&self) -> &BTreeSet<Position> {
        &self.unsafe_tiles
    }

    /// List where the team's own units started, also those who are dead by now, in the
    /// order of their IDs.
    #[must_use]
    pub fn starts(&self) -> &[Position] {
        &self.starts
    }

    /// Return the tiles where the team knows that somebody is standing.
    #[must_use]
    pub fn occupied(&self) -> BTreeSet<Position> {
        let own = self.squad.iter().map(|unit| unit.position());
        own.chain(self.enemies.iter().map(|enemy| enemy.position()))
            .collect()
    }

    /// Say whether the team knows of nothing in the way of a door beside one of its units.
    ///
    /// The unit itself is never in the way.
    #[must_use]
    pub fn can_use_door(&self, unit: &Unit, door: u32) -> bool {
        let occupied = self.occupied();
        let is_taken = |tile| tile != unit.position() && occupied.contains(&tile);
        self.grid.can_swing(door, is_taken)
    }
}
