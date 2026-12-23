//! Small maps for testing one rule at a time.

use xpired_engine::grid::Grid;
use xpired_engine::map_data::{
    ANYTHING, Edge, HIGH, HIGH_COVER, LOW_COVER, MapData, ObstacleData, Position, TerrainType, Tile,
};
use xpired_engine::rules::RULES;

pub(crate) const fn at(x: i32, y: i32) -> Position {
    upstairs(x, y, 0)
}

pub(crate) const fn upstairs(x: i32, y: i32, level: i32) -> Position {
    Position { x, y, level }
}

/// Name the west side (axis 0) or the north side (axis 1) of a tile on the ground.
pub(crate) const fn edge(x: i32, y: i32, axis: usize) -> Edge {
    Edge {
        x,
        y,
        level: 0,
        axis,
    }
}

/// Make flat ground with obstacles. It has grass, mud, water and a roof to choose from.
pub(crate) fn field(width: i32, height: i32, obstacles: Vec<ObstacleData>) -> MapData {
    let terrain = |letter, name: &str, passable, cost| TerrainType {
        letter,
        name: name.to_owned(),
        passable,
        cost,
    };
    MapData {
        name: "Field".to_owned(),
        width,
        height,
        terrain: vec![
            terrain('.', "grass", true, 0),
            terrain('m', "mud", true, 1),
            terrain('~', "water", false, 0),
        ],
        tiles: (0..height)
            .flat_map(|y| (0..width).map(move |x| floor(at(x, y), 0)))
            .collect(),
        obstacles,
        links: Vec::new(),
        structures: Vec::new(),
    }
}

pub(crate) const fn floor(at: Position, height: i32) -> Tile {
    Tile {
        at,
        terrain: '.',
        height,
        up: 0,
        rise: 0,
    }
}

fn obstacle(id: u32, kind: &str, height: i32) -> ObstacleData {
    ObstacleData {
        id,
        kind: kind.to_owned(),
        height,
        crossable: height < HIGH,
        cover: if height < HIGH { LOW_COVER } else { HIGH_COVER },
        hp: 6,
        toughness: ANYTHING,
        glass: false,
        starts_open: None,
        swings_into: None,
        tiles: Vec::new(),
        edge: None,
    }
}

pub(crate) fn wall(id: u32, place: Edge, height: i32) -> ObstacleData {
    ObstacleData {
        edge: Some(place),
        ..obstacle(id, "wall", height)
    }
}

pub(crate) fn a_crate(id: u32, place: Position, height: i32) -> ObstacleData {
    ObstacleData {
        tiles: vec![place],
        ..obstacle(id, "crate", height)
    }
}

/// Change the height of the tiles for which there is another one.
pub(crate) fn raise(mut map: MapData, height: impl Fn(Position) -> i32) -> MapData {
    for tile in &mut map.tiles {
        tile.height += height(tile.at);
    }
    map
}

#[expect(clippy::panic, reason = "A test has to stop when its own map is wrong")]
pub(crate) fn grid(map: &MapData) -> Grid {
    Grid::new(map, RULES).unwrap_or_else(|error| panic!("{error}"))
}
