//! The things in a [`Scene`]. In JSON, each kind is a list.
//!
//! All heights are on the scale of the sim engine, on which a storey is 8
//! (`docs/glossary.md#height`).

use std::collections::BTreeMap;

use serde::{Serialize, Serializer};
use xpired_engine::events::TeamId;
use xpired_engine::map_data::{Edge, Position};

/// Everything that there is to draw for one team at one moment, or only what is new in it.
#[derive(Clone, Debug, Default, Eq, PartialEq, Serialize)]
pub struct Scene {
    /// By position.
    #[serde(serialize_with = "as_list")]
    pub tiles: BTreeMap<Position, Tile>,
    /// By their IDs.
    #[serde(serialize_with = "as_list")]
    pub obstacles: BTreeMap<u32, Obstacle>,
    /// By their numbers in the map's list.
    #[serde(serialize_with = "as_list")]
    pub links: BTreeMap<usize, Link>,
    /// By their numbers in the map's list `structures`.
    #[serde(serialize_with = "as_list")]
    pub buildings: BTreeMap<usize, Building>,
    /// By their IDs: everybody on the team, the enemies in view, and the dead whom the team knows of.
    #[serde(serialize_with = "as_list")]
    pub units: BTreeMap<u32, Unit>,
    /// By the ID of the enemy.
    #[serde(serialize_with = "as_list")]
    pub markers: BTreeMap<u32, Marker>,
}

/// A program in C++ goes through a list. Each thing in it says itself which one it is, so the keys are
/// left out.
fn as_list<Key, Thing, S>(things: &BTreeMap<Key, Thing>, serializer: S) -> Result<S::Ok, S::Error>
where
    Thing: Serialize,
    S: Serializer,
{
    serializer.collect_seq(things.values())
}

/// Whose turn it is.
#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize)]
pub struct Turn {
    /// Counts from 1, and every team has a turn with the same number.
    pub number: u32,
    pub team: TeamId,
}

/// The ground or a floor. The first fields are as on the map.
#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
pub struct Tile {
    pub at: Position,
    /// The name of what it is made of, such as "grass".
    pub terrain: String,
    /// How high its low side is.
    pub height: i32,
    /// The side it rises toward: 0 is north, 1 east, 2 south and 3 west. It means nothing when `rise`
    /// is 0.
    pub up: usize,
    /// How much higher its high side is.
    pub rise: i32,
    /// Whether the team sees it now.
    pub in_view: bool,
}

/// A wall, a door, a crate, rubble, or anything else in the way. It has either an `edge` or `tiles`.
#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
pub struct Obstacle {
    pub id: u32,
    /// What it is called, such as "crate".
    pub kind: String,
    /// The health that it has left.
    pub hp: i32,
    /// Where it stands. On tiles that are not equally high, this is the lowest of them.
    pub foot: i32,
    /// How far up it blocks sight, or glass reaches. It is the same as `foot` for something that people
    /// see through, such as a wire fence. An open door blocks nothing, and its `top` is that of the closed
    /// one.
    pub top: i32,
    pub edge: Option<Edge>,
    pub tiles: Vec<Position>,
    /// Whether a door is open, and `None` for everything that is not a door.
    pub is_open: Option<bool>,
    /// The tile that a door swings into.
    pub swings_into: Option<Position>,
    /// Whether to draw it as something in view. That is so when the team sees one of the two tiles beside its
    /// `edge`, or one of its `tiles` or of those that share an edge with them. A corner is not enough.
    ///
    /// Why its own tiles are not enough: the near side of a high crate blocks the sight to the tile that the
    /// crate stands on. So whoever stands right in front of it would see it as something out of view.
    ///
    /// **This is no rule, and only about drawing.** Everybody knows every obstacle from the start, and
    /// learns of everything that breaks, in view or not.
    ///
    /// Where there is none of these tiles, the next level below that has one counts. On our own maps, that
    /// is a wall or a railing of an upper floor beside the hole above some stairs. So it looks the same as
    /// the wall below it. If there is no tile below either, it is never in view.
    pub in_view: bool,
}

/// A ladder or stairs.
#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
pub struct Link {
    pub number: usize,
    /// `ladder` or `stairs` on a map from the map generator.
    pub kind: String,
    pub a: Place,
    pub b: Place,
    /// Whether the team sees the tile at one of its two ends. As with an [`Obstacle`], this is no rule, and
    /// only about drawing.
    pub in_view: bool,
}

/// A tile, and how high its middle is.
#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize)]
pub struct Place {
    pub at: Position,
    pub height: i32,
}

/// A building that still stands.
#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
pub struct Building {
    pub number: usize,
    pub name: String,
    /// The tiles of all its floors and of its roof.
    pub tiles: Vec<Position>,
    /// When this is not `None`, the building is about to collapse. It falls when a turn of this team ends.
    pub falls_after_turn_of: Option<TeamId>,
}

/// Somebody whom the team sees, or whose body it knows of.
#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
pub struct Unit {
    pub id: u32,
    pub name: String,
    pub team: TeamId,
    pub at: Position,
    /// How high their feet are, which is the middle of the tile.
    pub height: i32,
    /// The health that they have left.
    pub hp: i32,
    /// The health that they started with.
    pub full_hp: i32,
    pub is_dead: bool,
    pub overwatch: bool,
    /// What the cover on each side of the tile takes off the chance to hit them, in percent: north, east,
    /// south and west, in this order. It is 0 where there is none (`docs/rules.md#cover`).
    ///
    /// The dead have four zeros. So there are always four numbers, and a program in C++ needs no code of its
    /// own for the dead.
    pub cover: [i32; 4],
}

/// Where the team last saw an enemy who is out of view now. `docs/glossary.md#marker` says when there is
/// none.
#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
pub struct Marker {
    /// The ID of the enemy.
    pub unit: u32,
    pub name: String,
    pub team: TeamId,
    pub at: Position,
    pub height: i32,
}
