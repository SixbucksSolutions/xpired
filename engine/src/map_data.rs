//! What a map is made of, as it is when a battle starts.
//!
//! This is the JSON that the Python engine saves. `src/xpired/map_data.py` explains every field,
//! and ADR0004 explains the whole.

use serde::{Deserialize, Serialize};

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
#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq)]
#[serde(from = "(i32, i32, i32, usize)")]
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

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct TerrainType {
    pub letter: char,
    pub name: String,
    pub passable: bool,
    pub cost: u32,
}

/// One place to stand on or look at. It is saved as a list of these fields.
#[derive(Clone, Copy, Debug, Deserialize)]
#[serde(from = "(i32, i32, i32, char, i32, usize, i32)")]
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

#[derive(Clone, Debug, Deserialize)]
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

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Link {
    pub a: Position,
    pub b: Position,
    pub kind: String,
    pub cost: u32,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Structure {
    pub name: String,
    pub tiles: Vec<Position>,
    pub obstacles: Vec<u32>,
    pub links: Vec<usize>,
    pub supports: Vec<u32>,
    pub needs: usize,
}

#[derive(Clone, Debug, Deserialize)]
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
