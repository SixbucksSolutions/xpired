//! The orders that go into a battle, and the events that come out.
//!
//! [`Order`] is what somebody tells a unit to do. [`Event`] is one thing that happened then, and one
//! order can lead to many. A UI subsystem shows a battle by going through the events in their order.
//!
//! Everything here can be written as JSON. An order and an event say in `type` which one they are:
//! `{"type":"unit_moved","unit":2,"to":[5,7,0]}`. The sim engine in Python writes the same JSON, apart
//! from what [`recordings`](crate::recordings) adds. A team is called `side` in it.
//!
//! What several types have in common:
//!
//! - A unit, an obstacle and a door have a number, their ID, which never changes during a battle.
//! - Chances are in percent, and `hp` is health.
//! - Distances are in tiles. Heights are on the scale of [`STOREY`](crate::map_data::STOREY).

use std::collections::BTreeMap;

use serde::{Deserialize, Serialize};

use crate::map_data::{MapData, ObstacleData, Position};
use crate::rules::Rules;
use crate::seed::Seed;

/// Stands for a unit in what a team knows, when the team does not see which one it was. No unit has
/// this ID.
pub const UNKNOWN_UNIT: u32 = 0;

/// The teams, in the order in which they take their turns.
#[derive(Clone, Copy, Debug, Deserialize, Eq, Hash, Ord, PartialEq, PartialOrd, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum TeamId {
    Soldiers,
    Aliens,
    /// Shows in a test that nothing depends on there being two.
    #[cfg(test)]
    Others,
}

/// What a unit fires. The rules read these numbers and never the name.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Weapon {
    pub name: String,
    /// Is added to the unit's own aim.
    pub aim: i32,
    /// Is added to the chance to hit for each tile closer than `close_range` in the rules.
    pub near: i32,
    /// Is taken off the chance to hit for each tile beyond `close_range`.
    pub far: i32,
    /// The least that a hit takes from the target's health. The dice choose from here up to
    /// `damage_high`, and a critical hit adds `critical_damage` from the rules.
    pub damage_low: i32,
    pub damage_high: i32,
    /// The chance that a hit is critical, in percent. A target that is flanked adds to it.
    pub critical: i32,
    /// How many shots it holds.
    pub clip: u32,
    /// How many actions a unit must have left to fire. Firing always uses all of them.
    pub actions: u32,
    /// How far it can hit an enemy that only a teammate sees. A unit can always fire as far as its own
    /// `sight`.
    pub reach: u32,
    /// What it takes from the health of the target's cover, when it damages that.
    pub cover_damage: i32,
    /// Whether every shot damages the target's cover, whatever comes of it. Other weapons do that only
    /// when the cover stops the shot.
    pub tears: bool,
}

/// What a unit throws. The rules read these numbers and never the name.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Grenade {
    pub name: String,
    /// How many tiles away it can land.
    pub reach: u32,
    /// The highest squared distance at which it hurts people.
    pub blast: u32,
    /// What it takes from the health of everybody it hurts. No dice are rolled for that.
    pub damage: i32,
    /// The highest squared distance to a tile whose obstacles it damages.
    pub wall_blast: u32,
    /// What it takes from the health of an obstacle.
    pub wall_damage: i32,
}

/// Somebody who fights, as they are when the battle starts.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct UnitSetup {
    /// At least 1, and nobody else in the battle has the same.
    pub id: u32,
    pub name: String,
    #[serde(rename = "side")]
    pub team: TeamId,
    pub position: Position,
    pub hp: i32,
    /// The chance to hit in percent, before the weapon, the distance, the height and the target's
    /// cover change it.
    pub aim: i32,
    /// How many tiles away it can see.
    pub sight: u32,
    /// The most that all steps of one move together may cost. A step to the next tile costs
    /// `step_cost` from the rules, or more.
    pub speed: u32,
    pub weapon: Weapon,
    /// It throws them in this order.
    pub grenades: Vec<Grenade>,
}

/// Everything a battle starts with. Together with the orders, it gives the whole battle again.
///
/// It holds the seed and every enemy, so a person who plays MUST NOT get it. What a team may know of
/// it is a [`TeamBriefing`].
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct BattleSetup {
    /// Every roll of the dice comes from it.
    pub seed: Seed,
    /// When the last team ends its turn with this number, the battle is over and nobody wins.
    pub max_turns: u32,
    pub rules: Rules,
    pub map: MapData,
    pub units: Vec<UnitSetup>,
}

/// How a battle starts, as far as one team knows: with its own units, and without the seed.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct TeamBriefing {
    #[serde(rename = "side")]
    pub team: TeamId,
    pub max_turns: u32,
    pub rules: Rules,
    pub map: MapData,
    pub units: Vec<UnitSetup>,
}

/// What somebody tells one of their units to do. `unit` is always the one that does it.
///
/// [`UnitChoices`](crate::choices::UnitChoices) lists what a unit can do now, so a game does not have
/// to know the rules.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(tag = "type", rename_all = "snake_case", deny_unknown_fields)]
pub enum Order {
    /// Walk. This takes one action, however short the way is.
    Move {
        unit: u32,
        /// Every tile on the way in its order, without the one where the unit stands now. Each has to
        /// be one step from the one before it.
        path: Vec<Position>,
    },
    /// Fire at an enemy. This takes all actions that are left.
    Shoot {
        unit: u32,
        /// The ID of the enemy.
        target: u32,
    },
    /// Throw the next grenade. This takes all actions that are left.
    ThrowGrenade {
        unit: u32,
        /// Where it explodes. It never lands anywhere else.
        at: Position,
    },
    /// Fire once at the first enemy who takes a step in the line of fire, until the next turn of the
    /// unit's team starts. This takes all actions that are left.
    Overwatch { unit: u32 },
    /// Fill the weapon. This takes one action.
    Reload { unit: u32 },
    /// Open a closed door beside the unit, or close an open one. This takes one action.
    UseDoor {
        unit: u32,
        /// The ID of the door, which is an obstacle.
        door: u32,
    },
    /// End the turn of the whole team, whatever actions are left.
    #[expect(
        clippy::empty_enum_variants_with_brackets,
        reason = "Without them, unknown fields would not be refused"
    )]
    EndTurn {},
}

/// What came of a shot.
#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum ShotResult {
    Hit,
    /// It hit, and does more damage.
    Critical,
    /// The target's cover stopped it. The roll was above the chance to hit by no more than the cover.
    Cover,
    /// The roll was higher than that.
    Miss,
}

/// Why a battle is over.
#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum EndReason {
    /// Fewer than two teams have anybody left.
    Eliminated,
    /// The last turn is over.
    TurnLimit,
}

/// One thing that happened.
///
/// A team learns only some of the events, and some with less in them. Where it does not see who did
/// something, the ID is [`UNKNOWN_UNIT`]. The documentation of an event says when a team is told
/// something else than what happened.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(tag = "type", rename_all = "snake_case", deny_unknown_fields)]
pub enum Event {
    /// The first event of every battle. No team gets it, because it gives everything away.
    BattleStarted(Box<BattleSetup>),
    /// What a team learns when the battle starts.
    ///
    /// This takes the place of `BattleStarted` in what one team knows. A recording never holds it.
    TeamBriefed(Box<TeamBriefing>),
    /// A team begins its turn, and all of its units have their actions back.
    TurnStarted {
        /// Counts from 1. Every team has a turn with the same number.
        turn: u32,
        #[serde(rename = "side")]
        team: TeamId,
    },
    /// Somebody gave an order that the rules allow. What came of it follows. Only the team that gave
    /// it is told.
    OrderGiven {
        #[serde(rename = "side")]
        team: TeamId,
        order: Order,
    },
    /// A unit took one step. A longer way is one event for each step.
    UnitMoved {
        unit: u32,
        /// Where it is now.
        to: Position,
    },
    /// Tiles a team can now see or no longer sees. Only that team is told.
    ///
    /// Tiles are numbers here, to keep this short: x + width * (y + height * level), with the width
    /// and the height of the map.
    SightChanged {
        #[serde(rename = "side")]
        team: TeamId,
        gained: Vec<u32>,
        lost: Vec<u32>,
    },
    /// A team can now see an enemy unit. The team itself gets `EnemySighted` instead.
    UnitSpotted {
        #[serde(rename = "side")]
        team: TeamId,
        unit: u32,
    },
    /// What a team learns when it spots an enemy.
    ///
    /// This takes the place of `UnitSpotted` in what one team knows. A recording never holds it.
    EnemySighted {
        #[serde(rename = "side")]
        team: TeamId,
        /// Who it is. The position is where the enemy stands now, and `hp` in here is what it started
        /// with.
        unit: Box<UnitSetup>,
        /// The health that it has left now.
        hp: i32,
        /// Whether it is on overwatch now.
        overwatch: bool,
    },
    /// A team can no longer see an enemy unit, which is still alive. When an enemy in view dies, there
    /// is only `UnitKilled`.
    UnitLost {
        #[serde(rename = "side")]
        team: TeamId,
        unit: u32,
    },
    /// An unseen unit fired, so an enemy team knows from where the shot came into its view. Or the
    /// unit met somebody at a door, and then the team knows where it is.
    UnitRevealed {
        /// The team that knows it now, and not the team of the unit. Only this team is told.
        #[serde(rename = "side")]
        team: TeamId,
        /// Always [`UNKNOWN_UNIT`] in what a team learns.
        unit: u32,
        /// After a shot, this is the last tile out of view on the way of the shot, and the unit can
        /// be anywhere behind it. After a blocked door, the unit is on this tile.
        at: Position,
    },
    /// A unit fired. The damage follows in events of its own.
    ///
    /// A team that does not see the unit is told another `start`, and nothing in the place of
    /// `chance`, `cover`, `flanked` and `roll`. Each of those could tell how far away the unit is.
    ShotFired {
        unit: u32,
        target: u32,
        /// Where the line of the shot starts. That is beside the shooter when the shooter leaned out.
        /// For a team that does not see the shooter, it is the last tile out of view on the way of
        /// the shot, as `docs/rules.md#a-shot-from-out-of-view` explains.
        start: Position,
        /// Where the line ends. That is beside the target when the target leaned out.
        end: Position,
        /// Whether it was a shot on overwatch.
        reaction: bool,
        /// The chance to hit in percent, with everything counted in.
        chance: Option<i32>,
        /// What the target's cover took off the chance to hit.
        cover: Option<i32>,
        /// Whether the target had less than low cover against this shot.
        flanked: Option<bool>,
        /// What the dice showed, from 1 to 100. The shot hit if it is not higher than `chance`.
        roll: Option<i32>,
        result: ShotResult,
    },
    /// A grenade went off. It hurt whoever stood on one of the tiles.
    GrenadeExploded {
        unit: u32,
        at: Position,
        tiles: Vec<Position>,
    },
    /// An obstacle took damage. It is gone when its `hp` is 0.
    ObstacleDamaged {
        obstacle: u32,
        /// How much damage it was, which can be more than the obstacle could still take.
        amount: i32,
        /// What it has left.
        hp: i32,
    },
    /// A building lost too many of its supports, so it is about to collapse.
    BuildingWeakened {
        /// Its number, counted from 0 in the map's list of `structures`.
        building: usize,
        /// The building comes down at the end of this team's next turn, or of its current one. It is
        /// the last team to have a turn before the one that caused this has another.
        #[serde(rename = "side")]
        team: TeamId,
    },
    /// A building came down. Its tiles above the ground, its links and its obstacles are gone.
    ///
    /// Everybody who was on one of its tiles dies, on any level, and that follows in events of their
    /// own. A team that did not see somebody die in there is not told. Nor does anything say which
    /// enemies it has to forget: all those whom it last knew on one of these tiles.
    BuildingCollapsed {
        /// Its number, counted from 0 in the map's list of `structures`.
        building: usize,
        /// Takes the place of the supports that were still standing, with the same IDs.
        rubble: Vec<ObstacleData>,
    },
    /// Somebody opened or closed a door, on the way through it or from beside it.
    DoorUsed {
        unit: u32,
        door: u32,
        /// Whether it is open now.
        is_open: bool,
    },
    /// Somebody could not open or close a door, because something is where it swings.
    DoorBlocked { unit: u32, door: u32 },
    /// A unit lost health.
    UnitDamaged {
        unit: u32,
        /// How much damage it was, which can be more than the unit had left.
        amount: i32,
        /// What it has left.
        hp: i32,
    },
    /// A unit died. This comes right after its `UnitDamaged`.
    UnitKilled {
        unit: u32,
        /// Who fired, threw the grenade or broke the building. That can be a friend, or the unit
        /// itself.
        by: u32,
    },
    /// A unit went on overwatch.
    OverwatchSet { unit: u32 },
    /// A unit filled its weapon.
    Reloaded { unit: u32 },
    /// The last event of every battle.
    BattleEnded {
        /// Is empty when time ran out, and when nobody is left at all.
        winner: Option<TeamId>,
        reason: EndReason,
        /// The number of the turn in which it ended.
        turn: u32,
    },
}

/// What happened after one order, or at the start of a battle.
#[derive(Clone, Debug, Default, Eq, PartialEq)]
pub struct Outcome {
    /// Everything. This gives away what the other teams do.
    pub events: Vec<Event>,
    /// What each team learned of it. This is all that a person who commands it may be sent.
    pub learned: BTreeMap<TeamId, Vec<Event>>,
}

impl Outcome {
    /// List what a team learned, which can be nothing.
    #[must_use]
    pub fn learned_by(&self, team: TeamId) -> &[Event] {
        self.learned.get(&team).map_or(&[], Vec::as_slice)
    }
}

/// Makes the first event of a battle, [`Event::BattleStarted`].
impl From<BattleSetup> for Event {
    fn from(setup: BattleSetup) -> Self {
        Self::BattleStarted(Box::new(setup))
    }
}
