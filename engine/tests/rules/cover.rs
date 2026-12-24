use xpired_engine::battle::terrain_grid::TerrainGrid;
use xpired_engine::cover::{Cover, cover_against, cover_around};
use xpired_engine::map_data::{HIGH, LOW, LOW_COVER, NORTH_EDGE, POOR_COVER, Position, WEST_EDGE};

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

/// Make ground that is this much higher from column 2 on, which is east of (1, 1).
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
    // North, east, south and west, in this order.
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
            wall(3, edge(2, 3, NORTH_EDGE), HIGH),
        ],
    ));
    assert_eq!(cover_against(&map, at(2, 2), at(4, 2)), by(2, 20));
    // The best one can be the first or the last of the two, in the order from the north.
    assert_eq!(cover_against(&map, at(2, 2), at(4, 0)), by(1, 40));
    assert_eq!(cover_against(&map, at(2, 2), at(4, 4)), by(3, 40));
    assert_eq!(cover_against(&map, at(2, 2), at(0, 2)), Cover::default());
    assert_eq!(cover_against(&map, at(2, 2), at(2, 2)), Cover::default());
}

#[test]
fn of_two_sides_that_are_equally_good_the_first_one_from_the_north_counts() {
    let [north, east, south, west] = [
        edge(2, 2, NORTH_EDGE),
        edge(3, 2, WEST_EDGE),
        edge(2, 3, NORTH_EDGE),
        edge(2, 2, WEST_EDGE),
    ];
    // Somebody at a corner of the map attacks the middle. Two sides of the target face them, each
    // with a low wall.
    for (attacker, later, first) in [
        (at(4, 0), east, north),
        (at(4, 4), south, east),
        (at(0, 4), west, south),
        (at(0, 0), west, north),
    ] {
        // The wall that has to win gets the higher ID and the later place in the list, so that
        // neither of them can be the reason. Then the other wall gives a little more, and wins.
        let mut walls = vec![wall(1, later, LOW), wall(2, first, LOW)];
        let map = grid(&field(5, 5, walls.clone()));
        assert_eq!(cover_against(&map, at(2, 2), attacker), by(2, 20));
        walls[0].cover = 21;
        let map = grid(&field(5, 5, walls));
        assert_eq!(cover_against(&map, at(2, 2), attacker), by(1, 21));
    }
}

#[test]
fn on_one_side_the_ground_comes_first_then_tiles_then_edges_and_then_the_lowest_id() {
    let place = edge(2, 1, WEST_EDGE);
    let step = |tile: Position| if tile.x > 1 { 4 } else { 0 };
    let mut things = vec![
        wall(4, place, LOW),
        wall(1, place, LOW),
        a_crate(3, at(2, 1), LOW),
        a_crate(2, at(2, 1), LOW),
    ];
    let behind = |things: &[_], height: &dyn Fn(Position) -> i32| {
        let map = grid(&raise(field(5, 3, things.to_vec()), height));
        cover_against(&map, at(1, 1), at(4, 1))
    };
    // Everything on the east side of the target gives 20. The first two are the walls, and the
    // ground gives as much when it is 4 higher there.
    assert_eq!(behind(&things[..2], &|_| 0), by(1, 20));
    assert_eq!(behind(&things, &|_| 0), by(2, 20));
    assert_eq!(behind(&things, &step), from_the_ground(20));
    // Whatever protects better comes before all of them, wherever it stands.
    things[0].cover = 21;
    assert_eq!(behind(&things, &|_| 0), by(4, 21));
    assert_eq!(behind(&things, &step), by(4, 21));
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
fn a_slope_protects_with_the_side_where_it_meets_the_target() {
    let (target, all) = (at(2, 2), [at(2, 1), at(3, 2), at(2, 3), at(1, 2)]);
    for (side, slope) in all.into_iter().enumerate() {
        // `side` and `up` are places in the list north, east, south, west. The slope is on one side
        // of the target and rises by 8. If it rises away from the target (`up` is `side`), it is 0
        // high where they meet. If it rises toward the target (`side + 2`), it is 8 high there. In
        // the two other cases, that side goes from 0 to 8, and its middle counts, which is 4.
        for (up, amount) in [(side, 0), (side + 1, 20), (side + 2, 40), (side + 3, 20)] {
            let mut land = field(5, 5, vec![]);
            for tile in land.tiles.iter_mut().filter(|tile| tile.at == slope) {
                (tile.up, tile.rise) = (up % 4, 8);
            }
            assert_eq!(cover_around(&grid(&land), target)[side], amount);
        }
    }
}

#[test]
fn something_down_in_a_ditch_protects_only_with_what_sticks_out() {
    // Each line has how high the ground beside the target is, how high the crate on it is, and its
    // cover. A crate that is 5 high in a ditch of -3 sticks out by 2.
    for (depth, height, amount) in [
        // An easy step down: all of the crate counts.
        (-2, 4, 20),
        (-2, 8, 40),
        // Deeper than that, only what sticks out does: 2, 3, 7 and 8.
        (-3, 5, 0),
        (-3, 6, 20),
        (-3, 10, 20),
        (-3, 11, 40),
        // Here -1, 2 and 3 stick out.
        (-9, 8, 0),
        (-9, 11, 0),
        (-9, 12, 20),
    ] {
        let map = grid(&raise(
            field(5, 3, vec![a_crate(1, at(2, 1), height)]),
            |tile| if tile.x == 2 { depth } else { 0 },
        ));
        let found = cover_against(&map, at(1, 1), at(4, 1));
        assert_eq!(found.amount, amount, "{height} high in a ditch of {depth}");
        assert_eq!(found.owner, (amount > 0).then_some(1));
    }
    // It sticks out by 8, which would be high cover. But it never protects better than on level
    // ground.
    let mut bush = a_crate(1, at(2, 1), 12);
    bush.cover = POOR_COVER;
    let map = grid(&raise(field(5, 3, vec![bush]), |tile| {
        if tile.x == 2 { -4 } else { 0 }
    }));
    assert_eq!(cover_against(&map, at(1, 1), at(4, 1)), by(1, 10));
    // On level ground, how high something is says nothing about its cover.
    let mut flat = a_crate(1, at(2, 1), 1);
    flat.cover = LOW_COVER;
    let map = grid(&field(5, 3, vec![flat]));
    assert_eq!(cover_against(&map, at(1, 1), at(4, 1)), by(1, 20));
    // A wall on the edge stands on the higher ground, so all of it counts.
    let map = grid(&raise(
        field(5, 3, vec![wall(1, edge(2, 1, WEST_EDGE), LOW)]),
        |tile| if tile.x == 2 { -9 } else { 0 },
    ));
    assert_eq!(cover_against(&map, at(1, 1), at(4, 1)), by(1, 20));
}
