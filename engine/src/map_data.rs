//! What a map is made of, as it is when a battle starts.
//!
//! This is the JSON that the Python engine saves. `src/xpired/map_data.py` explains every field,
//! and ADR0004 explains the whole.

use serde::{Deserialize, Serialize};

// Heights share one scale, whether they belong to the ground, an obstacle or a pair of eyes.
pub const LOW: i32 = 4;
pub const HIGH: i32 = 8;
/// From one floor of a building to the next.
pub const STOREY: i32 = 8;

// What the cover of an obstacle takes off the chance to hit somebody behind it.
pub const POOR_COVER: i32 = 10;
pub const LOW_COVER: i32 = 20;
pub const HIGH_COVER: i32 = 40;

// What it takes to break an obstacle.
pub const ANYTHING: i32 = 0;
pub const EXPLOSIONS: i32 = 1;
pub const UNBREAKABLE: i32 = 2;

/// North, east, south and west. A slope names its direction by its place in this list.
pub const DIRECTIONS: [(i32, i32); 4] = [(0, -1), (1, 0), (0, 1), (-1, 0)];
pub const DIAGONALS: [(i32, i32); 4] = [(1, -1), (1, 1), (-1, 1), (-1, -1)];

/// A place on the map. Positions are in order of X, then Y, then level, and rules depend on that.
#[derive(Clone, Copy, Debug, Deserialize, Eq, Hash, Ord, PartialEq, PartialOrd, Serialize)]
#[serde(from = "(i32, i32, i32)", into = "(i32, i32, i32)")]
pub struct Position {
    pub x: i32,
    pub y: i32,
    pub level: i32,
}

impl Position {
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

/// The west (axis 0) or north (axis 1) side of a tile, so that every edge has one name.
#[derive(Clone, Copy, Debug, Deserialize, Eq, Ord, PartialEq, PartialOrd, Serialize)]
#[serde(from = "(i32, i32, i32, usize)", into = "(i32, i32, i32, usize)")]
pub struct Edge {
    pub x: i32,
    pub y: i32,
    pub level: i32,
    pub axis: usize,
}

pub const WEST_EDGE: usize = 0;
pub const NORTH_EDGE: usize = 1;

impl Edge {
    /// Return the edge on one side of a tile. Exactly one of dx and dy is nonzero.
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

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct TerrainType {
    pub letter: char,
    pub name: String,
    pub passable: bool,
    pub cost: u32,
}

/// One place to stand on or look at. It is saved as a list of these fields.
#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(
    from = "(i32, i32, i32, char, i32, usize, i32)",
    into = "(i32, i32, i32, char, i32, usize, i32)"
)]
pub struct Tile {
    pub at: Position,
    pub terrain: char,
    /// How high its low side is.
    pub height: i32,
    /// The direction it rises toward, by its place in `DIRECTIONS`.
    pub up: usize,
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

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct ObstacleData {
    pub id: u32,
    pub kind: String,
    pub height: i32,
    pub crossable: bool,
    pub cover: i32,
    pub hp: i32,
    pub toughness: i32,
    pub glass: bool,
    pub starts_open: Option<bool>,
    pub swings_into: Option<Position>,
    pub tiles: Vec<Position>,
    pub edge: Option<Edge>,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Link {
    pub a: Position,
    pub b: Position,
    pub kind: String,
    pub cost: u32,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Structure {
    pub name: String,
    pub tiles: Vec<Position>,
    pub obstacles: Vec<u32>,
    pub links: Vec<usize>,
    pub supports: Vec<u32>,
    pub needs: usize,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct MapData {
    pub name: String,
    pub width: i32,
    pub height: i32,
    pub terrain: Vec<TerrainType>,
    pub tiles: Vec<Tile>,
    pub obstacles: Vec<ObstacleData>,
    pub links: Vec<Link>,
    pub structures: Vec<Structure>,
}
