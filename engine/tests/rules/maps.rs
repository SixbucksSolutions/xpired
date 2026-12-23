//! Dice, movement and sight, also on maps that no person would make.
//!
//! `tests/compare_engines.py` compares whole maps with the Python engine.
#![expect(
    clippy::indexing_slicing,
    reason = "That is how to change a field in JSON"
)]

use std::iter::repeat_with;

use proptest::collection::vec;
use proptest::prelude::*;
use serde_json::{Value, json};
use xpired_engine::battle::terrain_grid::{Spot, TerrainGrid};
use xpired_engine::errors::BadMapError;
use xpired_engine::map_data::{Edge, HIGH, LOW, MapData, NORTH_EDGE, Position, WEST_EDGE};
use xpired_engine::paths::{Stop, neighbors, reach};
use xpired_engine::seeded_random::SeededRandom;
use xpired_engine::sight::{Flight, is_open, sight_lines, visible_from};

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

fn wall(id: u32, height: i32, x: i32, y: i32, axis: usize) -> Value {
    obstacle(id, height, ("edge", json!([x, y, 0, axis])))
}

fn load(map: Value) -> Result<TerrainGrid, String> {
    let data: MapData = serde_json::from_value(map).map_err(|error| error.to_string())?;
    TerrainGrid::new(&data, RULES).map_err(|error: BadMapError| error.to_string())
}

/// Load a map that has nothing wrong with it.
#[expect(clippy::panic, reason = "A test has to stop when its own map is wrong")]
fn grid(map: Value) -> TerrainGrid {
    load(map).unwrap_or_else(|error| panic!("{error}"))
}

fn cost(grid: &TerrainGrid, start: Position, end: Position) -> Option<u32> {
    neighbors(grid, start)
        .into_iter()
        .find_map(|(tile, cost)| (tile == end).then_some(cost))
}

fn sees(grid: &TerrainGrid, a: Position, b: Position) -> bool {
    !sight_lines(grid, a, b).is_empty()
}

#[test]
fn dice_roll_what_the_python_engine_rolls() {
    let mut random = SeededRandom::new(7);
    let rolls: Vec<i32> = repeat_with(|| random.roll(1, 100)).take(8).collect();
    assert_eq!(rolls, [39, 2, 91, 59, 46, 25, 47, 33]);
    assert_eq!(random.roll(3, 3), 3);
    let mut whole = SeededRandom::new(u32::MAX);
    let widest: Vec<i32> = repeat_with(|| whole.roll(i32::MIN, i32::MAX))
        .take(3)
        .collect();
    assert_eq!(widest, [-206_488_670, -517_979_387, 1_850_395_135]);
}

#[test]
fn steps_cost_more_through_mud_and_over_low_walls() {
    let mut map = field(
        4,
        1,
        &[
            wall(1, LOW, 2, 0, WEST_EDGE),
            wall(2, HIGH, 3, 0, WEST_EDGE),
        ],
    );
    map["tiles"][0][3] = json!("m");
    let row = grid(map);
    assert_eq!(cost(&row, at(0, 0), at(1, 0)), Some(3));
    assert_eq!(cost(&row, at(1, 0), at(2, 0)), Some(3));
    assert_eq!(cost(&row, at(2, 0), at(3, 0)), None);
}

#[test]
fn the_height_of_a_step_decides_who_gets_across() {
    for (height, expected) in [(2, Some(2)), (3, Some(3)), (4, Some(3)), (5, None)] {
        let mut map = field(2, 1, &[]);
        map["tiles"][1][4] = json!(height);
        let step = grid(map);
        assert_eq!(cost(&step, at(0, 0), at(1, 0)), expected);
        assert_eq!(cost(&step, at(1, 0), at(0, 0)), expected);
    }
}

#[test]
fn a_low_wall_on_a_ledge_is_too_high_to_climb() {
    for (height, expected) in [(2, Some(3)), (4, None)] {
        let mut map = field(2, 1, &[wall(1, LOW, 1, 0, WEST_EDGE)]);
        map["tiles"][1][4] = json!(height);
        assert_eq!(cost(&grid(map), at(0, 0), at(1, 0)), expected);
    }
}

#[test]
fn the_first_of_two_equal_paths_comes_from_the_lower_position() {
    // The middle is water, so there is a way around it on each side.
    let mut map = field(3, 3, &[]);
    map["tiles"][4][3] = json!("~");
    let stops = reach(&grid(map), at(0, 0), None, &[]);
    let last = Stop {
        tile: at(2, 2),
        cost: 8,
        previous: Some(at(1, 2)),
    };
    assert_eq!(stops.last(), Some(&last));
    assert_eq!(stops.len(), 8);
}

#[test]
fn a_path_stays_within_its_budget_and_off_tiles_to_avoid() {
    let row = grid(field(5, 1, &[]));
    let last = |budget, avoid: &[Position]| {
        let stops = reach(&row, at(0, 0), budget, avoid);
        stops.last().map(|stop| stop.tile)
    };
    assert_eq!(last(None, &[]), Some(at(4, 0)));
    assert_eq!(last(Some(5), &[]), Some(at(2, 0)));
    assert_eq!(last(None, &[at(2, 0)]), Some(at(1, 0)));
}

#[test]
fn a_closed_door_and_a_wall_block_sight_until_they_are_gone() {
    let mut door = wall(1, HIGH, 1, 0, WEST_EDGE);
    door["starts_open"] = json!(false);
    door["swings_into"] = json!([1, 0, 0]);
    let mut row = grid(field(3, 1, &[door, wall(2, HIGH, 2, 0, WEST_EDGE)]));
    assert!(!sees(&row, at(0, 0), at(1, 0)));
    assert_eq!(row.use_door(1), Some(true));
    assert!(sees(&row, at(0, 0), at(1, 0)));
    assert!(!sees(&row, at(0, 0), at(2, 0)));
    assert!(row.destroy(2));
    assert!(sees(&row, at(0, 0), at(2, 0)));
    assert_eq!(row.use_door(1), Some(false));
    assert!(!sees(&row, at(0, 0), at(2, 0)));
    assert_eq!(row.use_door(2), None);
    assert!(!row.destroy(2));
}

#[test]
fn people_lean_around_high_cover() {
    let crates = [obstacle(1, HIGH, ("tiles", json!([[2, 2, 0]])))];
    let open = grid(field(5, 5, &crates));
    // Facing the crate to the east, right comes before left.
    let lines = [(at(1, 3), at(4, 2)), (at(1, 1), at(4, 2))];
    assert_eq!(sight_lines(&open, at(1, 2), at(4, 2)), lines);
    assert_eq!(
        sight_lines(&open, at(4, 2), at(1, 2)),
        lines.map(|(from, to)| (to, from))
    );
    assert!(!sees(&open, at(0, 2), at(4, 2)));
}

#[test]
fn a_building_that_falls_takes_its_roof_and_its_ladder_along() {
    let walls = [
        wall(1, HIGH, 1, 0, WEST_EDGE),
        wall(2, HIGH, 2, 0, WEST_EDGE),
    ];
    let mut map = field(3, 1, &walls);
    let roof = Position {
        x: 1,
        y: 0,
        level: 1,
    };
    if let Some(tiles) = map["tiles"].as_array_mut() {
        tiles.push(json!([1, 0, 1, ".", 8, 0, 0]));
    }
    map["links"] = json!([{"a": [0, 0, 0], "b": [1, 0, 1], "kind": "ladder", "cost": 4}]);
    map["structures"] = json!([{
        "name": "Hut", "tiles": [[1, 0, 0], [1, 0, 1]], "obstacles": [1, 2], "links": [0],
        "supports": [1, 2], "needs": 1,
    }]);
    let mut hut = grid(map);
    assert_eq!(cost(&hut, at(0, 0), roof), Some(4));
    assert!(sees(&hut, at(0, 0), roof));
    assert!(!sees(&hut, at(0, 0), at(2, 0)));
    let rubble = hut.collapse(0).unwrap_or_default();
    let ids: Vec<u32> = rubble.iter().map(|each| each.id).collect();
    assert_eq!(ids, [1, 2]);
    assert_eq!(hut.collapse(0), None);
    assert_eq!(hut.spot(roof).map(Spot::position), None);
    // The walls are rubble now, which people can climb and look over.
    assert_eq!(cost(&hut, at(0, 0), at(1, 0)), Some(3));
    assert!(sees(&hut, at(0, 0), at(2, 0)));
}

#[test]
fn a_wall_beside_a_hole_is_as_high_as_the_nearest_level_tile() {
    // The wall is on the edge between two holes. The nearest tile slopes, and the next two are
    // equally near, so the first one of those counts.
    let high_wall = obstacle(1, HIGH, ("edge", json!([3, 0, 1, WEST_EDGE])));
    let mut map = field(7, 1, &[high_wall]);
    if let Some(tiles) = map["tiles"].as_array_mut() {
        tiles.push(json!([0, 0, 1, ".", 12, 0, 0]));
        tiles.push(json!([1, 0, 1, ".", 8, 1, 4]));
        tiles.push(json!([6, 0, 1, ".", 10, 0, 0]));
    }
    let edge = Edge {
        x: 3,
        y: 0,
        level: 1,
        axis: WEST_EDGE,
    };
    let mut house = grid(map);
    let surface = |built: &TerrainGrid| built.side(edge).map(|side| side.surface);
    assert_eq!(surface(&house), Some(12));
    let upstairs = |x| Position { x, y: 0, level: 1 };
    // The wall is in the way upstairs, and not for people below it.
    assert!(!sees(&house, upstairs(0), upstairs(6)));
    assert!(sees(&house, at(0, 0), at(6, 0)));
    assert!(house.destroy(1));
    assert!(sees(&house, upstairs(0), upstairs(6)));
}

#[test]
fn a_bad_map_is_an_error_that_says_what_is_wrong() {
    type Change = fn(&mut Value);
    let changes: [(Change, &str); 9] = [
        (
            |map| map["tiles"][1] = map["tiles"][0].clone(),
            "two tiles at (0, 0, 0)",
        ),
        (
            |map| map["tiles"][1][0] = json!(-1),
            "(-1, 0, 0) is outside",
        ),
        (|map| map["tiles"][1][3] = json!("?"), "unknown terrain '?'"),
        (|map| map["tiles"][1][5] = json!(4), "toward direction 4"),
        (|map| map["tiles"][1][4] = json!(1_000_000), "1000000 high"),
        (
            |map| map["width"] = json!(2_000_000_000),
            "2000000000 by 3 tiles",
        ),
        (
            |map| map["obstacles"][0]["edge"] = Value::Null,
            "on an edge or on tiles",
        ),
        (
            |map| map["obstacles"][0]["edge"][3] = json!(2),
            "not on the map",
        ),
        (|map| map["size"] = json!(1), "unknown field `size`"),
    ];
    for (change, message) in changes {
        let mut map = field(3, 3, &[wall(1, LOW, 1, 1, NORTH_EDGE)]);
        change(&mut map);
        let error = load(map).err().unwrap_or_default();
        assert!(error.contains(message), "{error} does not say {message}");
    }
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
    fn sight_is_mutual(map in rough_maps(), start in 0..SIZE, row in 0..SIZE) {
        let rough = grid(map);
        let tile = at(start, row);
        let seen = visible_from(&rough, tile, 4);
        for spot in rough.spots() {
            let other = spot.position();
            let (dx, dy) = (other.x - tile.x, other.y - tile.y);
            prop_assert_eq!(seen.contains(&other), sees(&rough, tile, other) && dx * dx + dy * dy <= 16);
            prop_assert_eq!(seen.contains(&other), visible_from(&rough, other, 4).contains(&tile));
        }
    }

    #[test]
    fn an_arc_is_as_good_in_the_other_direction(map in rough_maps(), start in 0..SIZE, row in 0..SIZE) {
        let rough = grid(map);
        let tile = at(start, row);
        for spot in rough.spots() {
            let other = spot.position();
            prop_assert_eq!(
                is_open(&rough, tile, other, Flight::Arc),
                is_open(&rough, other, tile, Flight::Arc)
            );
        }
    }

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
