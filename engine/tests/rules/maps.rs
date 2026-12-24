//! Movement and sight, also on maps that no person would make.
//!
//! `tests/compare_engines.py` compares whole maps with the sim engine in Python.
#![expect(
    clippy::indexing_slicing,
    reason = "That is how to change a field in JSON"
)]

use proptest::collection::vec;
use proptest::prelude::*;
use serde_json::{Value, json};
use xpired_engine::battle::terrain_grid::TerrainGrid;
use xpired_engine::errors::BadMapError;
use xpired_engine::map_data::{Edge, HIGH, MapData, Position};
use xpired_engine::paths::reach;
use xpired_engine::sight::visible_from;

use crate::helpers::RULES;

const SIZE: i32 = 5;

const fn at(x: i32, y: i32) -> Position {
    Position { x, y, level: 0 }
}

/// Describe flat ground with obstacles and no buildings.
fn field(width: i32, height: i32, obstacles: &[Value]) -> Value {
    let tiles: Vec<Value> = (0..height)
        .flat_map(|y| (0..width).map(move |x| json!([x, y, 0, ".", 0, 0, 0])))
        .collect();
    json!({
        "name": "Field",
        "width": width,
        "height": height,
        "terrain": [
            {"letter": ".", "name": "grass", "passable": true, "cost": 0},
            {"letter": "m", "name": "mud", "passable": true, "cost": 1},
            {"letter": "~", "name": "water", "passable": false, "cost": 0},
        ],
        "tiles": tiles,
        "obstacles": obstacles,
        "links": [],
        "structures": [],
    })
}

fn obstacle(id: u32, height: i32, place: (&str, Value)) -> Value {
    let mut obstacle = json!({
        "id": id,
        "kind": "thing",
        "height": height,
        "crossable": height < HIGH,
        "cover": 20,
        "hp": 6,
        "toughness": 0,
        "glass": false,
        "starts_open": null,
        "swings_into": null,
        "tiles": [],
        "edge": null,
    });
    obstacle[place.0] = place.1;
    obstacle
}

fn load(map: Value) -> Result<TerrainGrid, String> {
    let data: MapData = serde_json::from_value(map).map_err(|error| error.to_string())?;
    TerrainGrid::new(&data, RULES).map_err(|error: BadMapError| error.to_string())
}

/// Make small maps with rough ground, slopes, a floor above it and walls.
fn rough_maps() -> impl Strategy<Value = Value> {
    let side = 0..SIZE;
    let surface = (
        any::<bool>(),
        prop_oneof![Just(0), Just(2), Just(4), Just(-4), Just(11)],
        0..4_usize,
        prop_oneof![4 => Just(0), 1 => Just(2), 1 => Just(4)],
    );
    let count = usize::try_from(SIZE * SIZE * 2).unwrap_or(0);
    let walls = (
        side.clone(),
        side,
        0..2_i32,
        0..2_usize,
        prop_oneof![Just(0), Just(4), Just(8)],
    );
    (vec(surface, count), vec(walls, 0..20)).prop_map(|(surfaces, walls)| {
        let places = (0..2)
            .flat_map(|level| (0..SIZE).flat_map(move |y| (0..SIZE).map(move |x| (x, y, level))));
        let tiles: Vec<Value> = places
            .zip(surfaces)
            .filter(|((_, _, level), (is_there, ..))| *level == 0 || *is_there)
            .map(|((x, y, level), (_, height, up, rise))| {
                json!([x, y, level, ".", height + 20 * level, up, rise])
            })
            .collect();
        let obstacles: Vec<Value> = (1..)
            .zip(walls)
            .map(|(id, (x, y, level, axis, height))| {
                obstacle(id, height, ("edge", json!([x, y, level, axis])))
            })
            .collect();
        let mut map = field(SIZE, SIZE, &obstacles);
        map["tiles"] = json!(tiles);
        map
    })
}

/// Replace one number somewhere in a map.
fn spoil(value: &mut Value, skip: &mut usize, number: i64) {
    match value {
        Value::Number(_) => {
            if *skip == 0 {
                *value = json!(number);
            }
            *skip = skip.wrapping_sub(1);
        }
        Value::Array(items) => items.iter_mut().for_each(|item| spoil(item, skip, number)),
        Value::Object(fields) => {
            fields
                .values_mut()
                .for_each(|field| spoil(field, skip, number));
        }
        Value::Null | Value::Bool(_) | Value::String(_) => {}
    }
}

proptest! {
    #[test]
    fn no_number_in_a_map_makes_the_engine_panic(
        map in rough_maps(),
        place in 0..700_usize,
        number in prop_oneof![any::<i64>(), -20_000..20_000_i64, -3..12_i64],
    ) {
        let mut spoiled = map;
        let mut skip = place;
        spoil(&mut spoiled, &mut skip, number);
        if let Ok(rough) = load(spoiled) {
            for x in 0..SIZE {
                let tile = at(x, x);
                prop_assert_eq!(reach(&rough, tile, None, &[]).is_empty(), rough.spot(tile).is_none());
                prop_assert_eq!(visible_from(&rough, tile, u32::MAX >> x).is_empty(), rough.spot(tile).is_none());
            }
        }
    }
}

#[test]
fn an_edge_has_one_name() {
    let edge = Edge::beside(at(1, 1), 1, 0);
    assert_eq!(edge, Edge::beside(at(2, 1), -1, 0));
    assert_eq!(Edge::beside(at(1, 1), 0, 1), Edge::beside(at(1, 2), 0, -1));
}
