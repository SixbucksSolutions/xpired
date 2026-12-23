//! What one side knows, and nothing else.

use std::collections::{BTreeMap, BTreeSet};

use crate::events::{Event, Side, Weapon};
use crate::grid::Grid;
use crate::map_data::Position;
use crate::shots::Shooter;

use super::unit::Unit;

/// What a side has learned so far.
#[derive(Clone, Debug, Default)]
pub struct Knowledge {
    events: Vec<Event>,
    /// In the order of the positions.
    sight: Vec<Position>,
    spotted: BTreeSet<u32>,
    last_known: BTreeMap<u32, Position>,
    last_seen: BTreeMap<Position, usize>,
}

impl Knowledge {
    /// List what the side was told. This is all that a person who commands it may be sent.
    #[must_use]
    pub fn events(&self) -> &[Event] {
        &self.events
    }

    /// List the tiles that somebody on this side sees now, in the order of their positions.
    #[must_use]
    pub fn sight(&self) -> &[Position] {
        &self.sight
    }

    #[must_use]
    pub fn sees(&self, tile: Position) -> bool {
        self.sight.binary_search(&tile).is_ok()
    }

    /// Return the IDs of the living enemies that are in view now.
    #[must_use]
    pub const fn spotted(&self) -> &BTreeSet<u32> {
        &self.spotted
    }

    /// Return where the side knows or believes each living enemy to be, by the ID of the enemy.
    ///
    /// Somebody out of view is where they were seen, heard or met last, until the side sees that
    /// nobody is there any more.
    #[must_use]
    pub const fn last_known(&self) -> &BTreeMap<u32, Position> {
        &self.last_known
    }

    /// Return when each tile went out of view: how many events the battle had by then.
    ///
    /// A tile that is in view again keeps its old number, and one that was never in view has none.
    #[must_use]
    pub const fn last_seen(&self) -> &BTreeMap<Position, usize> {
        &self.last_seen
    }

    pub(super) fn learn(&mut self, event: Event) {
        self.events.push(event);
    }

    /// Replace what the side sees, and return which tiles it gained and lost.
    ///
    /// - `now` has to be in the order of the positions, without repeating any.
    /// - `time` is how many events the battle has.
    pub(super) fn look(&mut self, now: Vec<Position>, time: usize) -> [Vec<Position>; 2] {
        if now == self.sight {
            return [Vec::new(), Vec::new()];
        }
        let gained = missing_from(&self.sight, &now);
        let lost = missing_from(&now, &self.sight);
        self.last_seen.extend(lost.iter().map(|&tile| (tile, time)));
        self.sight = now;
        [gained, lost]
    }

    /// Remember where an enemy is.
    pub(super) fn locate(&mut self, enemy: u32, at: Position) {
        self.last_known.insert(enemy, at);
    }

    /// Take note of an enemy in view, and say whether it was not in view before.
    pub(super) fn spot(&mut self, enemy: u32) -> bool {
        self.spotted.insert(enemy)
    }

    /// Take note that an enemy is out of view, and say whether it was in view before.
    ///
    /// Somebody who is not where the side last saw them could be anywhere, so that is forgotten as
    /// soon as the side sees the tile.
    pub(super) fn lose(&mut self, enemy: u32) -> bool {
        let last = self.last_known.get(&enemy);
        if last.is_some_and(|&last| self.sees(last)) {
            self.last_known.remove(&enemy);
        }
        self.spotted.remove(&enemy)
    }

    /// Forget an enemy who is dead.
    pub(super) fn forget(&mut self, enemy: u32) {
        self.spotted.remove(&enemy);
        self.last_known.remove(&enemy);
    }

    /// Correct where enemies are remembered to be, if there is another place for that.
    pub(super) fn relocate<Place>(&mut self, place: Place)
    where
        Place: Fn(Position) -> Option<Position>,
    {
        for tile in self.last_known.values_mut() {
            *tile = place(*tile).unwrap_or(*tile);
        }
    }
}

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

/// Everything that one side can base a decision on.
///
/// A bot gets this and nothing else. It holds the side's own units and the enemies in view, and
/// nothing in it leads to anybody else. Both sides know the map and which buildings are about to
/// fall. This does not compile, because the battle and its units are out of reach:
///
/// ```compile_fail,E0616
/// fn peek(view: &xpired_engine::battle::View<'_>) -> usize {
///     view.enemies()[0].unit.ammo() as usize
/// }
/// ```
#[derive(Clone, Debug)]
pub struct View<'battle> {
    side: Side,
    turn: u32,
    grid: &'battle Grid,
    knowledge: &'battle Knowledge,
    squad: Vec<&'battle Unit>,
    enemies: Vec<Enemy<'battle>>,
    unsafe_tiles: BTreeSet<Position>,
    starts: Vec<Position>,
}

impl<'battle> View<'battle> {
    /// Pick what a side knows from all the units, which come in the order of their IDs.
    pub(super) fn new<Units>(
        side: Side,
        turn: u32,
        grid: &'battle Grid,
        knowledge: &'battle Knowledge,
        units: Units,
        unsafe_tiles: BTreeSet<Position>,
    ) -> Self
    where
        Units: Iterator<Item = &'battle Unit>,
    {
        let (mut own, others): (Vec<&Unit>, Vec<&Unit>) =
            units.partition(|unit| unit.side() == side);
        let starts = own.iter().map(|unit| unit.setup().position).collect();
        own.retain(|unit| unit.is_alive());
        let in_view = |unit: &&Unit| unit.is_alive() && knowledge.spotted.contains(&unit.id());
        Self {
            side,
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
    pub const fn side(&self) -> Side {
        self.side
    }

    #[must_use]
    pub const fn turn(&self) -> u32 {
        self.turn
    }

    #[must_use]
    pub const fn grid(&self) -> &'battle Grid {
        self.grid
    }

    #[must_use]
    pub const fn knowledge(&self) -> &'battle Knowledge {
        self.knowledge
    }

    /// List the side's own living units, in the order of their IDs.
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

    /// List where the side's own units started, also those who are dead by now, in the order of their
    /// IDs.
    #[must_use]
    pub fn starts(&self) -> &[Position] {
        &self.starts
    }

    /// Return the tiles where the side knows that somebody is standing.
    #[must_use]
    pub fn occupied(&self) -> BTreeSet<Position> {
        let own = self.squad.iter().map(|unit| unit.position());
        own.chain(self.enemies.iter().map(|enemy| enemy.position()))
            .collect()
    }

    /// Say whether the side knows of nothing in the way of a door beside one of its units.
    ///
    /// The unit itself is never in the way.
    #[must_use]
    pub fn can_use_door(&self, unit: &Unit, door: u32) -> bool {
        let occupied = self.occupied();
        let is_taken = |tile| tile != unit.position() && occupied.contains(&tile);
        self.grid.can_swing(door, is_taken)
    }
}

/// List what is in one sorted list and not in another one.
fn missing_from(other: &[Position], tiles: &[Position]) -> Vec<Position> {
    let mut others = other.iter().peekable();
    let is_missing = |tile: &&Position| {
        while others.next_if(|known| known < tile).is_some() {}
        others.next_if_eq(tile).is_none()
    };
    tiles.iter().filter(is_missing).copied().collect()
}
