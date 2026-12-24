//! What a map is made of, as it is when a battle starts.
//!
//! [`MapData`] is the whole map, and a team gets it in the first event of a battle. It does not
//! change afterwards. The events tell what happens to it, such as a door that opens or a wall that
//! breaks.
//!
//! A map has four kinds of things:
//!
//! - A [`Tile`] is a place to stand on or look at.
//! - An obstacle ([`ObstacleData`]) stands on tiles, or on the [`Edge`] between two of them.
//! - A [`Link`] is a ladder or stairs.
//! - A [`Structure`] lists what belongs to one building.
//!
//! Obstacles, links and structures say which tiles they belong to. A tile says nothing about them,
//! so an obstacle or a link can disappear without a change to the tiles.
//!
//! X grows to the east and Y to the south. The level says which surface a tile belongs to, counted
//! from 0 for the ground, and not how high it is. A tile has a `height` for that.
//!
//! The sim engine in Python reads and writes the same JSON. `docs/adr/0004-map-format.md` has the
//! reasons for this format.

use serde::{Deserialize, Serialize};

/// The height of something low, such as a low wall or a car. With the usual rules, somebody who
/// stands on the same ground sees over it.
pub const LOW: i32 = 4;
/// The height of something high, such as a wall or a van. With the usual rules, nobody who stands
/// on the same ground sees over it.
pub const HIGH: i32 = 8;
/// The height from one floor of a building to the next.
///
/// All heights share this scale, whether they belong to the ground, an obstacle or a pair of eyes.
pub const STOREY: i32 = 8;

/// The `cover` of something that hardly protects, such as a wire fence or iron bars.
pub const POOR_COVER: i32 = 10;
/// The `cover` of something low, such as a low wall or a car.
pub const LOW_COVER: i32 = 20;
/// The `cover` of something high, such as a wall or a van.
pub const HIGH_COVER: i32 = 40;

/// The `toughness` of an obstacle that shots and explosions can damage.
pub const ANYTHING: i32 = 0;
/// The `toughness` of an obstacle that only explosions can damage.
pub const EXPLOSIONS: i32 = 1;
/// The `toughness` of an obstacle that nothing can damage.
pub const UNBREAKABLE: i32 = 2;

/// The ways to the north, east, south and west, each as X and Y.
///
/// A slope names its direction by its place in this list, counted from 0.
pub const DIRECTIONS: [(i32, i32); 4] = [(0, -1), (1, 0), (0, 1), (-1, 0)];
/// The ways to the northeast, southeast, southwest and northwest, each as X and Y.
pub const DIAGONALS: [(i32, i32); 4] = [(1, -1), (1, 1), (-1, 1), (-1, -1)];

/// A place on the map. In JSON, it is the list `[x, y, level]`.
///
/// Positions are in order of X, then Y, then level, and rules depend on that.
#[derive(Clone, Copy, Debug, Deserialize, Eq, Hash, Ord, PartialEq, PartialOrd, Serialize)]
#[serde(from = "(i32, i32, i32)", into = "(i32, i32, i32)")]
pub struct Position {
    pub x: i32,
    pub y: i32,
    pub level: i32,
}

impl Position {
    /// Return the place that is `dx` farther east and `dy` farther south, on the same level.
    ///
    /// Whether there is a tile is for the map to say.
    #[must_use]
    pub const fn beside(self, dx: i32, dy: i32) -> Self {
        Self {
            x: self.x + dx,
            y: self.y + dy,
            level: self.level,
        }
    }

    /// Return the square of the distance between two tiles, whatever their levels are.
    #[must_use]
    pub fn distance_squared(self, other: Self) -> u64 {
        let squared = |a: i32, b: i32| u64::from(a.abs_diff(b)).pow(2);
        // Two squares can be too large together for 64 bits when the numbers are far outside any
        // map. Then this returns the highest number that fits, instead of stopping the sim engine.
        squared(self.x, other.x).saturating_add(squared(self.y, other.y))
    }
}

impl From<(i32, i32, i32)> for Position {
    fn from((x, y, level): (i32, i32, i32)) -> Self {
        Self { x, y, level }
    }
}

impl From<Position> for (i32, i32, i32) {
    fn from(at: Position) -> Self {
        (at.x, at.y, at.level)
    }
}

/// The line between two tiles side by side, where a wall, a fence or a door can stand. In JSON, it
/// is the list `[x, y, level, axis]`.
///
/// It is always named as the west (axis 0) or north (axis 1) side of a tile, so that every edge has
/// one name. The east side of a tile is the west side of the next one, even if there is no tile.
#[derive(Clone, Copy, Debug, Deserialize, Eq, Ord, PartialEq, PartialOrd, Serialize)]
#[serde(from = "(i32, i32, i32, usize)", into = "(i32, i32, i32, usize)")]
pub struct Edge {
    pub x: i32,
    pub y: i32,
    pub level: i32,
    pub axis: usize,
}

/// The `axis` of an edge that is the west side of a tile.
pub const WEST_EDGE: usize = 0;
/// The `axis` of an edge that is the north side of a tile.
pub const NORTH_EDGE: usize = 1;

impl Edge {
    /// Return the edge on one side of a tile.
    ///
    /// `dx` and `dy` are the way to that side, as in [`DIRECTIONS`]. Exactly one of them is
    /// nonzero.
    #[must_use]
    pub const fn beside(tile: Position, dx: i32, dy: i32) -> Self {
        let Position { x, y, level } = tile;
        let (x, y, axis) = match (dx, dy) {
            (1, _) => (x + 1, y, WEST_EDGE),
            (0, 1) => (x, y + 1, NORTH_EDGE),
            (0, _) => (x, y, NORTH_EDGE),
            _ => (x, y, WEST_EDGE),
        };
        Self { x, y, level, axis }
    }
}

impl From<(i32, i32, i32, usize)> for Edge {
    fn from((x, y, level, axis): (i32, i32, i32, usize)) -> Self {
        Self { x, y, level, axis }
    }
}

impl From<Edge> for (i32, i32, i32, usize) {
    fn from(edge: Edge) -> Self {
        (edge.x, edge.y, edge.level, edge.axis)
    }
}

/// What a tile can be made of, such as grass or water. The rules read `passable` and `cost`, and
/// never the letter or the name.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct TerrainType {
    /// Stands for this terrain in every tile made of it. No other terrain on the map has the same.
    pub letter: char,
    pub name: String,
    /// Whether people can stand on it.
    pub passable: bool,
    /// Is added to the cost of a step onto such a tile or off it. Of the two tiles of a step, only
    /// the higher cost counts.
    pub cost: u32,
}

/// One place to stand on or look at.
///
/// In JSON, it is the list `[x, y, level, terrain, height, up, rise]`. A tile is level or slopes in
/// one direction. Whoever stands on it is in its middle, at `height` plus half of `rise`.
#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(
    from = "(i32, i32, i32, char, i32, usize, i32)",
    into = "(i32, i32, i32, char, i32, usize, i32)"
)]
pub struct Tile {
    pub at: Position,
    /// The `letter` of what it is made of.
    pub terrain: char,
    /// How high its low side is. A ditch is below 0.
    pub height: i32,
    /// The direction it rises toward, by its place in [`DIRECTIONS`]. It means nothing for a level
    /// tile.
    pub up: usize,
    /// How much higher its high side is than its low side. It is an even number, and 0 for a level
    /// tile.
    pub rise: i32,
}

impl From<(i32, i32, i32, char, i32, usize, i32)> for Tile {
    fn from(row: (i32, i32, i32, char, i32, usize, i32)) -> Self {
        let (x, y, level, terrain, height, up, rise) = row;
        Self {
            at: Position { x, y, level },
            terrain,
            height,
            up,
            rise,
        }
    }
}

impl From<Tile> for (i32, i32, i32, char, i32, usize, i32) {
    fn from(tile: Tile) -> Self {
        let Position { x, y, level } = tile.at;
        (x, y, level, tile.terrain, tile.height, tile.up, tile.rise)
    }
}

/// Something in the way, such as a wall, a crate or a door. It stands either on tiles or on an
/// edge.
///
/// A door is an obstacle on an edge that can open. An open one blocks nothing and protects nobody,
/// so `height`, `crossable` and `cover` are about a closed one.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct ObstacleData {
    /// No other obstacle on the map has the same.
    pub id: u32,
    /// What it is called, such as "crate". The rules never read it.
    pub kind: String,
    /// How far up it blocks sight, counted from what it stands on. Something people can see
    /// through, such as a wire fence, has 0.
    pub height: i32,
    /// Whether people can get across the edge it is on, by climbing over it or through a door. Nobody
    /// gets onto the tiles of an obstacle, whatever this says.
    pub crossable: bool,
    /// What it takes off the chance to hit somebody behind it, in percent.
    pub cover: i32,
    /// How much damage it can take before it is gone. Where nothing can damage it, this means
    /// nothing.
    pub hp: i32,
    /// What can damage it: [`ANYTHING`], [`EXPLOSIONS`] or nothing ([`UNBREAKABLE`]).
    pub toughness: i32,
    /// Whether it has glass in it, as a window has above its low wall.
    ///
    /// With a `height` of 0, it is a wall of nothing but glass. A shot or a grenade that goes
    /// through it breaks it, whatever its `hp` and its `toughness` are.
    pub glass: bool,
    /// Whether a door is open when the battle starts, and None for everything that is not a door.
    pub starts_open: Option<bool>,
    /// The tile on one side of a door that it moves through when it opens or closes, and None for
    /// everything that is not a door.
    pub swings_into: Option<Position>,
    /// The tiles it stands on, and nobody can stand on those. The list is empty for an obstacle on
    /// an edge.
    pub tiles: Vec<Position>,
    /// The edge it stands on, and None for an obstacle on tiles.
    pub edge: Option<Edge>,
}

/// A ladder or stairs between two tiles. People can use it in both directions.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Link {
    pub a: Position,
    pub b: Position,
    /// What it is: `ladder` or `stairs` on a map from the map generator. The rules never read it.
    pub kind: String,
    /// What it costs to go from one end to the other. The `cost` of the terrain is added.
    pub cost: u32,
}

/// What belongs to one building. Movement, sight and cover never read it.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Structure {
    pub name: String,
    /// The tiles of all its floors, the ground floor too, and of its roof.
    pub tiles: Vec<Position>,
    /// The IDs of its walls and of everything inside it or on its roof.
    pub obstacles: Vec<u32>,
    /// Its ladders and stairs, by their numbers in the map's list, counted from 0.
    pub links: Vec<usize>,
    /// The IDs of the obstacles that carry it.
    pub supports: Vec<u32>,
    /// How many of its supports have to be left for it to stand. With 0, it never collapses.
    pub needs: usize,
}

/// A whole map.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct MapData {
    pub name: String,
    /// How many tiles it has from west to east.
    pub width: i32,
    /// How many tiles it has from north to south.
    pub height: i32,
    /// Everything that its tiles are made of.
    pub terrain: Vec<TerrainType>,
    /// Its tiles on all levels. Where there is nothing, such as open air beside a roof or a hole in
    /// a floor, there is no tile. No rule depends on the order of this list.
    pub tiles: Vec<Tile>,
    pub obstacles: Vec<ObstacleData>,
    pub links: Vec<Link>,
    /// Its buildings. Events name a building by its place in this list, counted from 0.
    pub structures: Vec<Structure>,
}
