//! The orders that go into a battle and the events that come out.
//!
//! Their JSON is the one that the Python sim engine has, apart from what `recordings` adds to it.
//! `src/xpired/events.py` has the same types, and says "side" where a team is meant here.

use std::collections::BTreeMap;

use serde::{Deserialize, Serialize};

use crate::map_data::{MapData, ObstacleData, Position};
use crate::rules::Rules;
use crate::seed::Seed;

/// Stands for a unit in what a team knows, when the team has not seen which one it was.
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
    /// Is added for each tile closer than `close_range` in the rules.
    pub near: i32,
    /// Is taken off for each tile beyond `close_range`.
    pub far: i32,
    pub damage_low: i32,
    pub damage_high: i32,
    /// The chance that a hit is critical, in percent.
    pub critical: i32,
    /// How many shots it holds.
    pub clip: u32,
    /// How many actions a unit must have left to fire. Firing always uses all of them.
    pub actions: u32,
    /// How far it can hit an enemy that only a teammate sees.
    pub reach: u32,
    pub cover_damage: i32,
    /// Whether every shot damages the target's cover, even one that hits or misses.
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
    pub damage: i32,
    /// The highest squared distance to a tile whose obstacles it damages.
    pub wall_blast: u32,
    pub wall_damage: i32,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct UnitSetup {
    pub id: u32,
    pub name: String,
    #[serde(rename = "side")]
    pub team: TeamId,
    pub position: Position,
    pub hp: i32,
    pub aim: i32,
    pub sight: u32,
    pub speed: u32,
    pub weapon: Weapon,
    pub grenades: Vec<Grenade>,
}

/// Everything a battle starts with.
///
/// The first event of a battle holds it, and the Python sim engine calls it `BattleStarted` too.
/// `Event::from` makes that event.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct BattleSetup {
    pub seed: Seed,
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

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(tag = "type", rename_all = "snake_case", deny_unknown_fields)]
pub enum Order {
    Move {
        unit: u32,
        path: Vec<Position>,
    },
    Shoot {
        unit: u32,
        target: u32,
    },
    ThrowGrenade {
        unit: u32,
        at: Position,
    },
    Overwatch {
        unit: u32,
    },
    Reload {
        unit: u32,
    },
    /// Open a closed door beside the unit, or close an open one.
    UseDoor {
        unit: u32,
        door: u32,
    },
    #[expect(
        clippy::empty_enum_variants_with_brackets,
        reason = "Without them, unknown fields would not be refused"
    )]
    EndTurn {},
}

#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum ShotResult {
    Hit,
    Critical,
    /// The target's cover stopped it.
    Cover,
    Miss,
}

#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum EndReason {
    Eliminated,
    TurnLimit,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(tag = "type", rename_all = "snake_case", deny_unknown_fields)]
pub enum Event {
    BattleStarted(Box<BattleSetup>),
    /// What a team learns when the battle starts.
    ///
    /// This takes the place of `BattleStarted` in what one team knows. A recording never holds it.
    TeamBriefed(Box<TeamBriefing>),
    TurnStarted {
        turn: u32,
        #[serde(rename = "side")]
        team: TeamId,
    },
    OrderGiven {
        #[serde(rename = "side")]
        team: TeamId,
        order: Order,
    },
    UnitMoved {
        unit: u32,
        to: Position,
    },
    /// Tiles a team can now see or no longer sees.
    ///
    /// A tile's number is x + width * (y + height * level).
    SightChanged {
        #[serde(rename = "side")]
        team: TeamId,
        gained: Vec<u32>,
        lost: Vec<u32>,
    },
    /// A team can now see an enemy unit.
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
        unit: Box<UnitSetup>,
        hp: i32,
        overwatch: bool,
    },
    /// A team can no longer see an enemy unit.
    UnitLost {
        #[serde(rename = "side")]
        team: TeamId,
        unit: u32,
    },
    /// An unseen unit fired or met somebody at a door, so the other team knows where it is.
    UnitRevealed {
        #[serde(rename = "side")]
        team: TeamId,
        unit: u32,
        at: Position,
    },
    /// A shot. The line it took starts or ends beside a unit that leaned out.
    ShotFired {
        unit: u32,
        target: u32,
        start: Position,
        end: Position,
        reaction: bool,
        chance: i32,
        /// What the target's cover took off the chance to hit.
        cover: i32,
        flanked: bool,
        roll: i32,
        result: ShotResult,
    },
    /// A grenade went off. It hurt whoever stood on one of the tiles.
    GrenadeExploded {
        unit: u32,
        at: Position,
        tiles: Vec<Position>,
    },
    /// An obstacle took damage. It is gone when its hp reaches zero.
    ObstacleDamaged {
        obstacle: u32,
        amount: i32,
        hp: i32,
    },
    /// A building lost too many of its supports, so it is about to collapse.
    ///
    /// `building` is its number, counted from 0 in the map's list. It comes down at the end of the
    /// next turn of `team`, which is the last one before the team that caused it has another turn.
    BuildingWeakened {
        building: usize,
        #[serde(rename = "side")]
        team: TeamId,
    },
    /// A building came down. Its tiles above the ground, its links and its obstacles are gone.
    ///
    /// `rubble` takes the place of the supports that were still standing, with the same IDs.
    BuildingCollapsed {
        building: usize,
        rubble: Vec<ObstacleData>,
    },
    /// Somebody opened or closed a door, on the way through it or from beside it.
    DoorUsed {
        unit: u32,
        door: u32,
        is_open: bool,
    },
    /// Somebody could not open or close a door, because something is where it swings.
    DoorBlocked {
        unit: u32,
        door: u32,
    },
    UnitDamaged {
        unit: u32,
        amount: i32,
        hp: i32,
    },
    UnitKilled {
        unit: u32,
        by: u32,
    },
    OverwatchSet {
        unit: u32,
    },
    Reloaded {
        unit: u32,
    },
    BattleEnded {
        winner: Option<TeamId>,
        reason: EndReason,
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

impl From<BattleSetup> for Event {
    fn from(setup: BattleSetup) -> Self {
        Self::BattleStarted(Box::new(setup))
    }
}
