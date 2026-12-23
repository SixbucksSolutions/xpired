//! What protects somebody, and how well.

use xpired_engine::battle::terrain_grid::TerrainGrid;
use xpired_engine::cover::{Cover, cover_against, cover_around};
use xpired_engine::map_data::{HIGH, LOW, NORTH_EDGE, POOR_COVER, Position, WEST_EDGE};

use crate::helpers::{a_crate, at, edge, field, grid, raise, wall};

const fn by(owner: u32, amount: i32) -> Cover {
    Cover {
        amount,
        owner: Some(owner),
    }
}

const fn from_the_ground(amount: i32) -> Cover {
    Cover {
        amount,
        owner: None,
    }
}

/// Look from a tile in the middle to the east, over ground that is this high from there on.
fn beside_a_step(height: i32) -> TerrainGrid {
    grid(&raise(field(5, 3, vec![]), |tile| {
        if tile.x > 1 { height } else { 0 }
    }))
}

#[test]
fn each_side_of_a_tile_has_its_own_cover() {
    let map = grid(&field(
        3,
        3,
        vec![
            wall(1, edge(1, 1, NORTH_EDGE), HIGH),
            wall(2, edge(2, 1, WEST_EDGE), LOW),
            a_crate(3, at(0, 1), HIGH),
        ],
    ));
    assert_eq!(cover_around(&map, at(1, 1)), [40, 20, 0, 40]);
    assert_eq!(cover_around(&map, at(5, 5)), [0; 4]);
}

#[test]
fn only_cover_that_faces_the_attacker_counts_and_the_best_of_it() {
    let map = grid(&field(
        5,
        5,
        vec![
            wall(1, edge(2, 2, NORTH_EDGE), HIGH),
            wall(2, edge(3, 2, WEST_EDGE), LOW),
        ],
    ));
    assert_eq!(cover_against(&map, at(2, 2), at(4, 2)), by(2, 20));
    assert_eq!(cover_against(&map, at(2, 2), at(4, 0)), by(1, 40));
    assert_eq!(cover_against(&map, at(2, 2), at(0, 4)), Cover::default());
    assert_eq!(cover_against(&map, at(2, 2), at(2, 2)), Cover::default());
}

#[test]
fn of_two_sides_that_are_equally_good_the_first_one_from_the_north_counts() {
    let map = grid(&field(
        5,
        5,
        vec![
            wall(1, edge(3, 2, WEST_EDGE), LOW),
            wall(2, edge(2, 2, NORTH_EDGE), LOW),
        ],
    ));
    assert_eq!(cover_against(&map, at(2, 2), at(4, 0)), by(2, 20));
}

#[test]
fn a_shot_gets_to_a_crate_before_a_wall_that_protects_as_well() {
    let place = edge(2, 1, WEST_EDGE);
    let obstacles = vec![wall(1, place, HIGH), a_crate(2, at(2, 1), HIGH)];
    let map = grid(&field(4, 3, obstacles));
    assert_eq!(cover_against(&map, at(1, 1), at(3, 1)), by(2, 40));
    let walls = vec![wall(5, place, LOW), wall(4, place, LOW)];
    let two = grid(&field(4, 3, walls));
    assert_eq!(cover_against(&two, at(1, 1), at(3, 1)), by(4, 20));
}

#[test]
fn an_open_door_protects_nobody() {
    let mut door = wall(1, edge(2, 1, WEST_EDGE), HIGH);
    door.starts_open = Some(false);
    door.swings_into = Some(at(2, 1));
    let mut map = grid(&field(4, 3, vec![door]));
    assert_eq!(cover_against(&map, at(1, 1), at(3, 1)), by(1, 40));
    assert_eq!(map.use_door(1), Some(true));
    assert_eq!(cover_against(&map, at(1, 1), at(3, 1)), Cover::default());
}

#[test]
fn the_height_of_a_step_decides_the_cover_below_it() {
    for (height, amount) in [(2, 0), (3, 20), (7, 20), (8, 40)] {
        let map = beside_a_step(height);
        assert_eq!(
            cover_against(&map, at(1, 1), at(4, 1)),
            from_the_ground(amount)
        );
        assert_eq!(cover_against(&map, at(2, 1), at(0, 1)), Cover::default());
    }
}

#[test]
fn the_ground_wins_when_a_wall_on_it_protects_only_as_well() {
    let mut fence = wall(1, edge(2, 1, WEST_EDGE), LOW);
    let step = |tile: Position| if tile.x > 1 { 4 } else { 0 };
    let map = grid(&raise(field(5, 3, vec![fence.clone()]), step));
    assert_eq!(cover_against(&map, at(1, 1), at(4, 1)), from_the_ground(20));
    fence.cover = 21;
    let better = grid(&raise(field(5, 3, vec![fence]), step));
    assert_eq!(cover_against(&better, at(1, 1), at(4, 1)), by(1, 21));
}

#[test]
fn something_down_in_a_ditch_protects_only_with_what_sticks_out() {
    for (depth, height, amount) in [
        (-4, 8, 20),
        (-4, 6, 0),
        (-4, 12, 40),
        (-8, 8, 0),
        (-2, 4, 20),
    ] {
        let map = grid(&raise(
            field(5, 3, vec![a_crate(1, at(2, 1), height)]),
            |tile| if tile.x == 2 { depth } else { 0 },
        ));
        let found = cover_against(&map, at(1, 1), at(4, 1));
        assert_eq!(found.amount, amount, "{height} high in a ditch of {depth}");
        assert_eq!(found.owner, (amount > 0).then_some(1));
    }
    // It never protects better than on level ground.
    let mut bush = a_crate(1, at(2, 1), 12);
    bush.cover = POOR_COVER;
    let map = grid(&raise(field(5, 3, vec![bush]), |tile| {
        if tile.x == 2 { -4 } else { 0 }
    }));
    assert_eq!(cover_against(&map, at(1, 1), at(4, 1)), by(1, 10));
}
