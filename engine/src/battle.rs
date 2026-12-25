//! The rules of a battle. Orders go in, events come out.
//!
//! The same setup and orders always produce the same events. Nothing here draws anything or decides
//! what a unit should do. The work is split like this:
//!
//! - `checks` says which orders are allowed.
//! - `referee` runs the turns, and writes down what happens.
//! - `actions` carries them out: moves, doors, shots and grenades.
//! - `losses` breaks obstacles and buildings, and hurts people.
//! - `senses` says who sees what, and who learns of what happened.
//! - `battlefield_knowledge` holds what one team knows, and `team_view` is what it can decide from.
//! - `battlefield` is the ground with all teams on it. The ground is a `terrain_grid`.
//!
//! Wherever something happens to several units, obstacles or buildings, it happens in the order of
//! their numbers, from the lowest to the highest.
//!
//! Some of this looks more complicated than it has to be: no events are kept, the grid does not say
//! who stands on a tile, and nothing asks for "the other team". The reasons are in
//! `docs/architecture.md#what-is-inside-a-battle`.

mod actions;
pub mod battlefield;
pub mod battlefield_knowledge;
mod checks;
mod losses;
mod referee;
mod senses;
pub mod team_view;
pub mod terrain_grid;
#[cfg(test)]
mod tests;

use std::collections::BTreeSet;

use crate::choices::{Blast, UnitChoices, blast_of, choices_for};
use crate::errors::{BadSetupError, IllegalOrderError};
use crate::events::{BattleSetup, Grenade, Order, Outcome, TeamId};
use crate::map_data::Position;
use crate::seeded_random::{Purpose, SeededRandom};

use self::battlefield::Battlefield;
use self::battlefield::unit::{Fallen, Unit};
use self::battlefield_knowledge::BattlefieldKnowledge;
use self::referee::Referee;
use self::team_view::TeamView;
use self::terrain_grid::TerrainGrid;

/// One battle, from its setup to its end. Only orders can change it.
///
/// [`new`](Self::new) starts it, [`submit`](Self::submit) carries out one order after the other, and
/// [`is_over`](Self::is_over) says when to stop. In between, [`choices`](Self::choices) lists what
/// the team that moves can do.
///
/// Whoever holds a `Battle` can find out everything about it. What a person or a bot may know is in
/// [`Outcome::learned`], [`choices`](Self::choices), [`preview`](Self::preview) and
/// [`view`](Self::view).
///
/// It keeps no events, because the setup and the orders give all of them again.
#[derive(Clone, Debug)]
pub struct Battle {
    setup: BattleSetup,
    orders: Vec<Order>,
    state: BattleState,
}

#[derive(Clone, Debug)]
struct BattleState {
    random: SeededRandom,
    turn: Turn,
    /// How many events there were so far. It serves as a clock that is the same in every replay: a
    /// team notes by it when a tile went out of view.
    event_count: usize,
    battlefield: Battlefield,
}

#[derive(Clone, Copy, Debug)]
struct Turn {
    /// Counts from 1, and all teams have a turn with the same number. When time has run out, it is
    /// one higher than the limit, and `is_over` goes by that.
    number: u32,
    team_moving: TeamId,
}

impl Battle {
    /// Start a battle, and return it with what happened first: the first team begins its turn, and
    /// everybody looks around.
    ///
    /// # Errors
    ///
    /// Returns what is wrong with the setup, such as a number outside its limits, a unit on a tile
    /// where nobody can stand, or only one team.
    pub fn new(setup: BattleSetup) -> Result<(Self, Outcome), BadSetupError> {
        let random = SeededRandom::new(setup.seed, Purpose::Battle);
        Self::with_random(setup, random)
    }

    /// Start a battle in which the dice roll these numbers, one after the other. This is for tests.
    ///
    /// A roll that is not possible, or one more than there are, stops the test. Whoever calls this
    /// has to check in the end that `rolls_left` is 0.
    ///
    /// # Errors
    ///
    /// The same as for [`new`](Self::new).
    #[cfg(feature = "loaded-dice")]
    pub fn with_rolls(
        setup: BattleSetup,
        rolls: Vec<i32>,
    ) -> Result<(Self, Outcome), BadSetupError> {
        Self::with_random(setup, SeededRandom::loaded(rolls))
    }

    /// Return how many of the rolls that a test asked for did not come up yet.
    #[cfg(feature = "loaded-dice")]
    #[must_use]
    pub fn rolls_left(&self) -> usize {
        self.state.random.rolls_left()
    }

    fn with_random(
        setup: BattleSetup,
        random: SeededRandom,
    ) -> Result<(Self, Outcome), BadSetupError> {
        if setup.max_turns < 1 {
            return Err("A battle needs at least one turn.".to_owned().into());
        }
        let battlefield = Battlefield::new(&setup)?;
        let turn = Turn {
            number: 1,
            team_moving: battlefield.first_team(),
        };
        let mut battle = Self {
            setup,
            orders: Vec::new(),
            state: BattleState {
                random,
                turn,
                event_count: 0,
                battlefield,
            },
        };
        let start = Referee::new(&mut battle).start();
        Ok((battle, start))
    }

    /// Run a battle again from its setup and orders.
    ///
    /// It returns what happened at the start and after each order, one after the other. Whether that
    /// is the same as when the battle was played is for the caller to compare.
    ///
    /// # Errors
    ///
    /// Returns what is wrong with the setup, or why the first order that is not allowed is not.
    pub fn replay(
        setup: BattleSetup,
        orders: Vec<Order>,
    ) -> Result<(Self, Vec<Outcome>), BadSetupError> {
        let (mut battle, start) = Self::new(setup)?;
        let mut outcomes = vec![start];
        for order in orders {
            let outcome = battle.submit(order);
            outcomes.push(outcome.map_err(|error| error.to_string())?);
        }
        Ok((battle, outcomes))
    }

    /// Carry out an order and return what happened. An illegal order changes nothing.
    ///
    /// # Errors
    ///
    /// Returns why the rules do not allow the order right now.
    pub fn submit(&mut self, order: Order) -> Result<Outcome, IllegalOrderError> {
        self.check(&order)?;
        Ok(Referee::new(self).follow(order))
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

    /// Return the map as it is now. It does not say who stands where.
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

    /// Return what a team sees, and what it remembers.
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

    /// List what each living unit of the team that moves can do now, in the order of their IDs. Once
    /// the battle is over, the list is empty.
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
        let view = self.view(self.team_moving());
        Ok(blast_of(
            &view,
            self.living(unit),
            self.next_grenade(unit),
            at,
        ))
    }

    /// Return where a unit was when it last looked around and what it saw, if that is remembered.
    ///
    /// It is forgotten as soon as anything on the map changes. This is for the test that compares it
    /// with a fresh look.
    #[must_use]
    pub fn remembered_view(&self, unit: u32) -> Option<(Position, Vec<Position>)> {
        self.state.battlefield.remembered_view(unit)
    }

    /// Return a unit that has to be alive. For an ID from outside, use [`unit`](Self::unit).
    fn living(&self, id: u32) -> &Unit {
        self.state.battlefield.living(id)
    }

    /// Return the team of a unit that has to be in this battle, alive or dead. For an ID from
    /// outside, use [`team_of`](Self::team_of).
    fn team_with(&self, unit: u32) -> TeamId {
        self.state.battlefield.team_with(unit)
    }

    /// Return the grenade that a unit throws next. `check` MUST have allowed the throw.
    #[expect(
        clippy::panic,
        reason = "`check` allows a throw only to somebody who has a grenade left"
    )]
    fn next_grenade(&self, unit: u32) -> &Grenade {
        let Some(grenade) = self.living(unit).grenades().first() else {
            panic!("Unit {unit} throws a grenade, but it has none left.")
        };
        grenade
    }

    fn teams_left(&self) -> Vec<TeamId> {
        let mut teams = self.teams();
        teams.retain(|&team| self.state.battlefield.units_of(team).next().is_some());
        teams
    }
}
