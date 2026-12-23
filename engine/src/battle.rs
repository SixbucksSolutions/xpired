//! The rules of a battle. Orders go in, events come out.
//!
//! The same setup and orders always produce the same events. Nothing here draws anything or decides
//! what a unit should do. The work is split like this:
//!
//! - `checks` says which orders are allowed.
//! - `actions` carries them out: moves, doors, shots and grenades.
//! - `losses` breaks obstacles and buildings, and hurts people.
//! - `senses` says who sees what, and who learns of what happened.
//! - `battlefield_knowledge` holds what one team knows, and `team_view` is what it can decide from.
//! - `battlefield` is the `terrain_grid` with what each unit sees on it.
//! - `unit` is somebody who fights.
//!
//! Wherever something happens to several units, obstacles or buildings, it happens in the order of
//! their numbers, from the lowest to the highest.

mod actions;
mod battlefield;
pub mod battlefield_knowledge;
mod checks;
mod losses;
mod senses;
pub mod team_view;
pub mod terrain_grid;
pub mod unit;

use std::collections::{BTreeMap, BTreeSet};

use crate::choices::{Blast, UnitChoices, blast_of, choices_for};
use crate::errors::{BadSetupError, IllegalOrderError};
use crate::events::{BattleSetup, EndReason, Event, FORMAT, Order, TeamId, UNKNOWN_UNIT};
use crate::map_data::Position;
use crate::seeded_random::SeededRandom;

use self::battlefield::Battlefield;
use self::battlefield_knowledge::BattlefieldKnowledge;
use self::team_view::TeamView;
use self::terrain_grid::TerrainGrid;
use self::unit::Unit;

/// One battle, from its setup to its end. Only orders can change it.
#[derive(Clone, Debug)]
pub struct Battle {
    field: Battlefield,
    units: BTreeMap<u32, Unit>,
    turn: u32,
    max_turns: u32,
    team_moving: TeamId,
    is_over: bool,
    events: Vec<Event>,
    known: PerTeam<BattlefieldKnowledge>,
    /// The buildings that are about to collapse, each with the unit that caused it.
    collapsing: BTreeMap<usize, u32>,
    random: SeededRandom,
}

/// One of something for each team.
#[derive(Clone, Debug, Default)]
struct PerTeam<T> {
    soldiers: T,
    aliens: T,
}

impl<T> PerTeam<T> {
    const fn of(&self, team: TeamId) -> &T {
        match team {
            TeamId::Soldiers => &self.soldiers,
            TeamId::Aliens => &self.aliens,
        }
    }

    const fn of_mut(&mut self, team: TeamId) -> &mut T {
        match team {
            TeamId::Soldiers => &mut self.soldiers,
            TeamId::Aliens => &mut self.aliens,
        }
    }
}

impl Battle {
    /// Start a battle.
    ///
    /// # Errors
    ///
    /// Returns what is wrong when the setup makes no sense.
    pub fn new(setup: BattleSetup) -> Result<Self, BadSetupError> {
        let random = SeededRandom::new(setup.seed);
        Self::with_random(setup, random)
    }

    /// Start a battle in which the dice roll these numbers, one after the other. This is for tests.
    ///
    /// A roll that is not possible, or one more than there are, stops the test. Whoever calls this
    /// has to check in the end that `rolls_left` is 0.
    ///
    /// # Errors
    ///
    /// Returns what is wrong when the setup makes no sense.
    #[cfg(feature = "loaded-dice")]
    pub fn with_rolls(setup: BattleSetup, rolls: Vec<i32>) -> Result<Self, BadSetupError> {
        Self::with_random(setup, SeededRandom::loaded(rolls))
    }

    /// Return how many of the rolls that a test asked for did not come up yet.
    #[cfg(feature = "loaded-dice")]
    #[must_use]
    pub fn rolls_left(&self) -> usize {
        self.random.rolls_left()
    }

    fn with_random(setup: BattleSetup, random: SeededRandom) -> Result<Self, BadSetupError> {
        let grid = TerrainGrid::new(&setup.map, setup.rules)?;
        let units = place_units(&setup, &grid)?;
        let mut battle = Self {
            field: Battlefield::new(grid),
            units,
            turn: 1,
            max_turns: setup.max_turns,
            team_moving: TeamId::Soldiers,
            is_over: false,
            events: Vec::new(),
            known: PerTeam::default(),
            collapsing: BTreeMap::new(),
            random,
        };
        battle.record(setup.into());
        battle.start_turn();
        battle.refresh_sight();
        Ok(battle)
    }

    /// Run a recorded battle again from its setup and orders.
    ///
    /// The result says what this engine makes of them. Whether that is the same as what was recorded
    /// is for the caller to compare.
    ///
    /// # Errors
    ///
    /// Returns what is wrong when there is no setup, or when an order is not allowed.
    pub fn replay(events: &[Event]) -> Result<Self, BadSetupError> {
        let Some((Event::BattleStarted(setup), rest)) = events.split_first() else {
            let message = "A recording starts with a battle_started event.";
            return Err(message.to_owned().into());
        };
        let mut battle = Self::new(setup.as_ref().clone())?;
        for event in rest {
            if let Event::OrderGiven { order, why, .. } = event {
                let result = battle.submit(order.clone(), why);
                result.map_err(|error| error.to_string())?;
            }
        }
        Ok(battle)
    }

    /// Carry out an order and return what happened. An illegal order changes nothing.
    ///
    /// # Errors
    ///
    /// Returns why the rules do not allow the order right now.
    pub fn submit(&mut self, order: Order, why: &str) -> Result<&[Event], IllegalOrderError> {
        self.check(&order)?;
        let before = self.events.len();
        self.record(Event::OrderGiven {
            team: self.team_moving,
            order: order.clone(),
            why: why.to_owned(),
        });
        self.carry_out(order);
        Ok(self.events.get(before..).unwrap_or_default())
    }

    #[must_use]
    pub const fn grid(&self) -> &TerrainGrid {
        self.field.grid()
    }

    /// List all units in the order of their IDs, also those who are dead.
    pub fn units(&self) -> impl Iterator<Item = &Unit> {
        self.units.values()
    }

    #[must_use]
    pub fn unit(&self, id: u32) -> Option<&Unit> {
        self.units.get(&id)
    }

    #[must_use]
    pub const fn turn(&self) -> u32 {
        self.turn
    }

    /// Return the team that gives orders now.
    #[must_use]
    pub const fn team_moving(&self) -> TeamId {
        self.team_moving
    }

    #[must_use]
    pub const fn is_over(&self) -> bool {
        self.is_over
    }

    /// List everything that happened. This gives away what the other team does.
    #[must_use]
    pub fn events(&self) -> &[Event] {
        &self.events
    }

    /// Return what a team has learned so far.
    #[must_use]
    pub const fn known(&self, team: TeamId) -> &BattlefieldKnowledge {
        self.known.of(team)
    }

    /// Return everything that a team can base a decision on.
    #[must_use]
    pub fn view(&self, team: TeamId) -> TeamView<'_> {
        TeamView::new(
            team,
            self.turn,
            self.grid(),
            self.known(team),
            self.units(),
            self.unsafe_tiles(),
        )
    }

    /// Return the tiles of every building that is about to collapse. Both teams know them.
    #[must_use]
    pub fn unsafe_tiles(&self) -> BTreeSet<Position> {
        let structures = self.grid().structures();
        self.collapsing
            .keys()
            .filter_map(|number| structures.get(number))
            .flat_map(|building| building.tiles.iter().copied())
            .collect()
    }

    /// List what each living unit of the active team can do now. Once the battle is over, that is
    /// nobody.
    #[must_use]
    pub fn choices(&self) -> Vec<UnitChoices> {
        if self.is_over {
            return Vec::new();
        }
        let view = self.view(self.team_moving);
        let squad = view.squad().iter();
        squad.map(|unit| choices_for(&view, unit)).collect()
    }

    /// Work out what a grenade would do, as far as the team that throws it knows.
    ///
    /// # Errors
    ///
    /// Returns why the throw is not allowed right now.
    pub fn preview(&self, unit: u32, at: Position) -> Result<Blast, IllegalOrderError> {
        self.check(&Order::ThrowGrenade { unit, at })?;
        let grenade = self.unit(unit).and_then(|unit| unit.grenades().first());
        let view = self.view(self.team_moving);
        Ok(grenade.map_or_else(Blast::default, |grenade| blast_of(&view, grenade, at)))
    }

    /// Return where a unit was when it last looked around and what it saw, if that is remembered.
    ///
    /// It is forgotten as soon as anything on the map changes. A test compares it with a fresh look.
    #[must_use]
    pub fn remembered_view(&self, unit: u32) -> Option<(Position, Vec<Position>)> {
        self.field.remembered_view(unit)
    }

    /// Return a unit that is part of this battle, whether it is alive or dead.
    #[expect(
        clippy::indexing_slicing,
        reason = "Every ID in here comes from the list of units, and nobody is ever taken off it"
    )]
    fn who(&self, id: u32) -> &Unit {
        &self.units[&id]
    }

    fn living(&self, team: TeamId) -> impl Iterator<Item = &Unit> {
        self.units()
            .filter(move |unit| unit.is_alive() && unit.team() == team)
    }

    /// Change something about a unit.
    fn change<Change>(&mut self, unit: u32, change: Change)
    where
        Change: FnOnce(&mut Unit),
    {
        if let Some(unit) = self.units.get_mut(&unit) {
            change(unit);
        }
    }

    fn start_turn(&mut self) {
        self.record(Event::TurnStarted {
            turn: self.turn,
            team: self.team_moving,
        });
        let actions = self.grid().rules().actions_per_turn;
        for unit in self.units.values_mut() {
            if unit.is_alive() && unit.team() == self.team_moving {
                unit.start_turn(actions);
            }
        }
    }

    fn end_turn(&mut self) {
        for unit in self.units.values_mut() {
            if unit.team() == self.team_moving {
                unit.use_all_actions();
            }
        }
        self.collapse_buildings();
        if self.is_over {
            return;
        }
        if self.team_moving == TeamId::Aliens {
            if self.turn >= self.max_turns {
                self.end(None, EndReason::TurnLimit);
                return;
            }
            self.turn += 1;
        }
        self.team_moving = self.team_moving.other();
        self.start_turn();
    }

    fn end(&mut self, winner: Option<TeamId>, reason: EndReason) {
        self.is_over = true;
        self.record(Event::BattleEnded {
            winner,
            reason,
            turn: self.turn,
        });
    }
}

/// Check the units of a setup, and put them where they start.
fn place_units(
    setup: &BattleSetup,
    grid: &TerrainGrid,
) -> Result<BTreeMap<u32, Unit>, BadSetupError> {
    let refuse = |message: String| Err(message.into());
    if setup.format != FORMAT {
        return refuse(format!(
            "This engine reads format {FORMAT}, not {}.",
            setup.format
        ));
    }
    if setup.max_turns < 1 {
        return refuse("A battle needs at least one turn.".to_owned());
    }
    let mut units = BTreeMap::new();
    let mut positions = BTreeSet::new();
    for unit in &setup.units {
        if unit.id == UNKNOWN_UNIT {
            return refuse(format!("A unit cannot have the ID {UNKNOWN_UNIT}."));
        }
        if !grid.is_standable(unit.position) {
            let at: (i32, i32, i32) = unit.position.into();
            return refuse(format!("{} cannot stand at {at:?}.", unit.name));
        }
        let is_new = units.insert(unit.id, Unit::new(unit.clone())?).is_none();
        if !is_new || !positions.insert(unit.position) {
            return refuse("Every unit needs its own ID and its own tile.".to_owned());
        }
    }
    for team in TeamId::BOTH {
        if units.values().all(|unit| unit.team() != team) {
            return refuse("Both teams need at least one unit.".to_owned());
        }
    }
    // The ground never loses any room, so there will always be a tile left to land on.
    let is_free = |tile: &Position| tile.level == 0 && grid.is_standable(*tile);
    let room = setup.map.tiles.iter().filter(|tile| is_free(&tile.at));
    if !setup.map.structures.is_empty() && room.count() < units.len() {
        return refuse("The ground needs room for everybody, in case a building falls.".to_owned());
    }
    Ok(units)
}
