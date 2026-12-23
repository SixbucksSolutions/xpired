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
//! - `battlefield` is the ground with all teams on it. The ground is a `terrain_grid`.
//!
//! Wherever something happens to several units, obstacles or buildings, it happens in the order of
//! their numbers, from the lowest to the highest.

mod actions;
pub mod battlefield;
pub mod battlefield_knowledge;
mod checks;
mod losses;
mod senses;
pub mod team_view;
pub mod terrain_grid;

use std::collections::BTreeSet;

use crate::choices::{Blast, UnitChoices, blast_of, choices_for};
use crate::errors::{BadSetupError, IllegalOrderError};
use crate::events::{BattleSetup, EndReason, Event, FORMAT, Order, TeamId};
use crate::map_data::Position;
use crate::seeded_random::SeededRandom;

use self::battlefield::Battlefield;
use self::battlefield::unit::{Fallen, Unit};
use self::battlefield_knowledge::BattlefieldKnowledge;
use self::team_view::TeamView;
use self::terrain_grid::TerrainGrid;

/// One battle, from its setup to its end. Only orders can change it.
#[derive(Clone, Debug)]
pub struct Battle {
    /// How it started. This never changes.
    setup: BattleSetup,
    /// Every order so far. Together with the setup, they give everything else.
    orders: Vec<Order>,
    state: BattleState,
    events: Vec<Event>,
}

/// Everything about a battle that changes while it is played.
#[derive(Clone, Debug)]
struct BattleState {
    random: SeededRandom,
    turn: Turn,
    /// How many events there were so far. It dates when a tile was in view last.
    event_count: usize,
    battlefield: Battlefield,
}

/// Whose turn it is. Every team has one with the same number, one after the other.
#[derive(Clone, Copy, Debug)]
struct Turn {
    /// Counts from 1. When time has run out, it is one higher than the limit.
    number: u32,
    team_moving: TeamId,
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
        self.state.random.rolls_left()
    }

    fn with_random(setup: BattleSetup, random: SeededRandom) -> Result<Self, BadSetupError> {
        if setup.format != FORMAT {
            let format = setup.format;
            return Err(format!("This engine reads format {FORMAT}, not {format}.").into());
        }
        if setup.max_turns < 1 {
            return Err("A battle needs at least one turn.".to_owned().into());
        }
        let battlefield = Battlefield::new(&setup)?;
        let turn = Turn {
            number: 1,
            team_moving: battlefield.first_team(),
        };
        let mut battle = Self {
            setup: setup.clone(),
            orders: Vec::new(),
            state: BattleState {
                random,
                turn,
                event_count: 0,
                battlefield,
            },
            events: Vec::new(),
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
        self.orders.push(order.clone());
        self.record(Event::OrderGiven {
            team: self.team_moving(),
            order: order.clone(),
            why: why.to_owned(),
        });
        self.carry_out(order);
        Ok(self.events.get(before..).unwrap_or_default())
    }

    /// Return how the battle started.
    #[must_use]
    pub const fn setup(&self) -> &BattleSetup {
        &self.setup
    }

    /// List every order so far.
    #[must_use]
    pub fn orders(&self) -> &[Order] {
        &self.orders
    }

    #[must_use]
    pub const fn grid(&self) -> &TerrainGrid {
        self.state.battlefield.grid()
    }

    /// List the teams in the order in which they take their turns.
    #[must_use]
    pub fn teams(&self) -> Vec<TeamId> {
        self.state.battlefield.teams()
    }

    /// Return the team that somebody is on, or was on until they died.
    #[must_use]
    pub fn team_of(&self, unit: u32) -> Option<TeamId> {
        self.state.battlefield.team_of(unit)
    }

    /// List everybody who is alive, in the order of their IDs.
    #[must_use]
    pub fn units(&self) -> Vec<&Unit> {
        self.state.battlefield.units()
    }

    /// Return a living unit.
    #[must_use]
    pub fn unit(&self, id: u32) -> Option<&Unit> {
        self.state.battlefield.unit(id)
    }

    /// List everybody who died, one team after the other.
    pub fn fallen(&self) -> impl Iterator<Item = &Fallen> {
        self.state.battlefield.fallen()
    }

    /// Return the number of the turn. When time has run out, it is one higher than the limit.
    #[must_use]
    pub const fn turn(&self) -> u32 {
        self.state.turn.number
    }

    /// Return the team that gives orders now.
    #[must_use]
    pub const fn team_moving(&self) -> TeamId {
        self.state.turn.team_moving
    }

    /// Say whether time has run out, or fewer than two teams have anybody left.
    #[must_use]
    pub fn is_over(&self) -> bool {
        self.turn() > self.setup.max_turns || self.teams_left().len() < 2
    }

    /// List everything that happened. This gives away what the other teams do.
    #[must_use]
    pub fn events(&self) -> &[Event] {
        &self.events
    }

    /// Return what a team has learned so far.
    ///
    /// # Panics
    ///
    /// Panics when that team is not in this battle.
    #[must_use]
    pub fn known(&self, team: TeamId) -> &BattlefieldKnowledge {
        self.state.battlefield.knowledge(team)
    }

    /// Return everything that a team can base a decision on.
    ///
    /// # Panics
    ///
    /// Panics when that team is not in this battle.
    #[must_use]
    pub fn view(&self, team: TeamId) -> TeamView<'_> {
        TeamView::new(team, self.turn(), &self.state.battlefield, &self.setup)
    }

    /// Return the tiles of every building that is about to collapse. All teams know them.
    #[must_use]
    pub fn unsafe_tiles(&self) -> BTreeSet<Position> {
        self.grid().unsafe_tiles()
    }

    /// List what each living unit of the team that moves can do now. Once the battle is over, that
    /// is nobody.
    #[must_use]
    pub fn choices(&self) -> Vec<UnitChoices> {
        if self.is_over() {
            return Vec::new();
        }
        let view = self.view(self.team_moving());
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
        let view = self.view(self.team_moving());
        Ok(grenade.map_or_else(Blast::default, |grenade| blast_of(&view, grenade, at)))
    }

    /// Return where a unit was when it last looked around and what it saw, if that is remembered.
    ///
    /// It is forgotten as soon as anything on the map changes. A test compares it with a fresh look.
    #[must_use]
    pub fn remembered_view(&self, unit: u32) -> Option<(Position, Vec<Position>)> {
        self.state.battlefield.remembered_view(unit)
    }

    /// List the teams with somebody left.
    fn teams_left(&self) -> Vec<TeamId> {
        let mut teams = self.teams();
        teams.retain(|&team| self.state.battlefield.units_of(team).next().is_some());
        teams
    }

    fn start_turn(&mut self) {
        let team = self.team_moving();
        self.record(Event::TurnStarted {
            turn: self.turn(),
            team,
        });
        let actions = self.grid().rules().actions_per_turn;
        let battlefield = &mut self.state.battlefield;
        battlefield.change_all(team, |unit| unit.start_turn(actions));
    }

    fn end_turn(&mut self) {
        let team = self.team_moving();
        let battlefield = &mut self.state.battlefield;
        battlefield.change_all(team, Unit::use_all_actions);
        let next = battlefield.team_after(team);
        self.collapse_buildings();
        if self.is_over() {
            return;
        }
        if next.is_none() {
            self.state.turn.number += 1;
            if self.is_over() {
                self.end(None, EndReason::TurnLimit);
                return;
            }
        }
        let first = self.state.battlefield.first_team();
        self.state.turn.team_moving = next.unwrap_or(first);
        self.start_turn();
    }

    fn end(&mut self, winner: Option<TeamId>, reason: EndReason) {
        self.record(Event::BattleEnded {
            winner,
            reason,
            // The number has moved on already when time has run out.
            turn: self.turn().min(self.setup.max_turns),
        });
    }
}
