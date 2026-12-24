//! Who sees whom, who leans, and the order of the lines between two units.
//!
//! `tests/compare_engines.py` asks a third program, which only follows the written rules, about whole
//! maps and about many small ones with everything in them.

use std::ops::Range;

use xpired_engine::battle::terrain_grid::TerrainGrid;
use xpired_engine::map_data::{
    Edge, HIGH, LOW, Link, MapData, NORTH_EDGE, ObstacleData, Position, Tile, WEST_EDGE,
};
use xpired_engine::sight::{Flight, can_see, is_open, shattered_by, sight_lines, visible_from};

use crate::helpers::{a_crate, at, door, edge, field, floor, grid, pane, raise, upstairs, wall};

const NORTH: usize = 0;
const EAST: usize = 1;
/// The `eye_height` of the rules.
const EYES: i32 = 6;

/// Say whether two units see each other. That has to be the same in both directions, and the three
/// functions that answer it have to agree.
fn sees(map: &TerrainGrid, a: Position, b: Position) -> bool {
    let is_seen = can_see(map, a, b);
    assert_eq!(can_see(map, b, a), is_seen, "{a:?} and {b:?}");
    for (from, to) in [(a, b), (b, a)] {
        assert_eq!(sight_lines(map, from, to).is_empty(), !is_seen);
        assert_eq!(visible_from(map, from, 20).contains(&to), is_seen);
    }
    is_seen
}

/// Make a slope that rises toward `up`, a place in the list north, east, south, west.
fn ramp(at: Position, height: i32, up: usize, rise: i32) -> Tile {
    Tile {
        up,
        rise,
        ..floor(at, height)
    }
}

/// Make a row of 8 tiles from west to east, with some tiles in the place of level ground.
///
/// Nobody can lean around something that is across the row, because there is no tile beside the
/// row. So a test finds out exactly what blocks the straight line.
fn row(tiles: Vec<Tile>, obstacles: Vec<ObstacleData>) -> MapData {
    let mut map = field(8, 1, obstacles);
    map.tiles
        .retain(|old| tiles.iter().all(|tile| tile.at != old.at));
    map.tiles.extend(tiles);
    map
}

/// Swap X and Y in a map, so that what was in the east is in the south. Links stay as they are.
fn turned(mut map: MapData) -> MapData {
    let turn = |old: Position| upstairs(old.y, old.x, old.level);
    (map.width, map.height) = (map.height, map.width);
    for tile in &mut map.tiles {
        tile.at = turn(tile.at);
        // North (0) changes places with west (3), and east (1) with south (2).
        tile.up = 3 - tile.up;
    }
    for obstacle in &mut map.obstacles {
        obstacle.tiles = obstacle.tiles.iter().copied().map(turn).collect();
        obstacle.edge = obstacle.edge.map(|old| Edge {
            x: old.y,
            y: old.x,
            level: old.level,
            axis: 1 - old.axis,
        });
    }
    map
}

/// Put the ground at both ends of a row where eyes are this high, and return those two tiles.
fn with_eyes_at(mut map: MapData, height: i32) -> (TerrainGrid, Position, Position) {
    let end = at(map.width - 1, map.height - 1);
    for tile in &mut map.tiles {
        if tile.at == at(0, 0) || tile.at == end {
            tile.height = height - EYES;
        }
    }
    (grid(&map), at(0, 0), end)
}

const fn beside(x: i32, level: i32) -> Edge {
    Edge {
        level,
        ..edge(x, 0, WEST_EDGE)
    }
}

/// A name, a row, how high its ground reaches, and the heights at which something above the ground
/// blocks. For example, `4, 4..8` says that a level line does not get through below 4 because of
/// the ground, nor at 4 to 7 because of something that stands on it. At 8 it gets past.
type Case = (&'static str, MapData, i32, Range<i32>);

/// Look along each row at every height, from below the ground to far above everything. With the
/// eyes equally high at both ends, the line is level. So this measures how high things are. Every
/// map is also turned around, because walls in the two directions are stored differently.
fn check(cases: Vec<Case>) {
    for (what, map, ground, above) in cases {
        for map in [map.clone(), turned(map)] {
            for height in -9..=24 {
                let (map, a, b) = with_eyes_at(map.clone(), height);
                let is_blocked = height < ground || above.contains(&height);
                assert_eq!(sees(&map, a, b), !is_blocked, "{what}, at {height}");
            }
        }
    }
}

fn on(tile: Position, height: i32) -> ObstacleData {
    a_crate(1, tile, height)
}

/// Make a level tile on level 1, this high.
const fn up(x: i32, height: i32) -> Tile {
    floor(upstairs(x, 0, 1), height)
}

#[test]
fn ground_blocks_up_to_its_higher_side_and_a_floor_only_what_goes_through_it() {
    let step = (4..7).map(|x| floor(at(x, 0), 4)).collect();
    check(vec![
        ("Level ground", row(vec![], vec![]), 0, 0..0),
        ("A step", row(step, vec![]), 4, 0..0),
        (
            "The high side of a slope",
            row(vec![ramp(at(4, 0), 0, EAST, 4)], vec![]),
            4,
            0..0,
        ),
        // A level line cannot get from one side of a level floor to the other, so it never goes
        // through.
        ("A thin floor", row(vec![up(4, 8)], vec![]), 0, 0..0),
        (
            // At 8 and at 12, the line only touches the floor. In between it goes through.
            "A floor that slopes from 8 to 12",
            row(vec![ramp(upstairs(4, 0, 1), 8, EAST, 4)], vec![]),
            0,
            9..12,
        ),
    ]);
}

#[test]
fn an_obstacle_blocks_from_its_foot_up_to_its_top() {
    let step = |xs: Range<i32>| xs.map(|x| floor(at(x, 0), 4)).collect();
    let along = (1..)
        .zip(0..8)
        .map(|(id, x)| wall(id, edge(x, 0, NORTH_EDGE), HIGH));
    let ditch = || vec![floor(at(4, 0), -4)];
    let slope = vec![ramp(at(4, 0), 0, EAST, 4)];
    let fence = |height| vec![wall(1, beside(4, 0), height)];
    // The level 1 above tile 4 is lower than on both sides of it.
    let floors = || vec![up(3, 12), up(4, 8), up(5, 12)];
    check(vec![
        ("A wire fence", row(vec![], fence(0)), 0, 0..0),
        (
            "A low wall on a step up",
            row(step(4..7), fence(LOW)),
            4,
            4..8,
        ),
        (
            "A low wall on a step down",
            row(step(1..4), fence(LOW)),
            4,
            4..8,
        ),
        ("Walls along the way", row(vec![], along.collect()), 0, 0..0),
        ("A crate", row(vec![], vec![on(at(4, 0), 4)]), 0, 0..4),
        (
            "A log that fits into its ditch",
            row(ditch(), vec![on(at(4, 0), 4)]),
            0,
            0..0,
        ),
        (
            "Something that sticks out of its ditch",
            row(ditch(), vec![on(at(4, 0), 6)]),
            0,
            0..2,
        ),
        (
            "A crate that is as high as its slope on every side",
            row(slope, vec![on(at(4, 0), 4)]),
            4,
            4..8,
        ),
        (
            "A wall on the higher of two floors",
            row(floors(), vec![wall(1, beside(4, 1), HIGH)]),
            0,
            12..20,
        ),
        (
            "A crate upstairs, only from the higher floors around it on",
            row(floors(), vec![on(upstairs(4, 0, 1), HIGH)]),
            0,
            12..16,
        ),
    ]);
}

#[test]
fn a_wall_beside_a_hole_stands_as_high_as_the_nearest_level_tile() {
    let slope = |x| ramp(upstairs(x, 0, 1), 16, EAST, 2);
    let with_wall = |x, tiles| row(tiles, vec![wall(1, beside(x, 1), HIGH)]);
    // Level 1 has tiles only where the case says so, and none right beside the wall. The first
    // argument of `with_wall` is the tile right east of the wall. The distance to the nearest level
    // tile counts from there. So for a wall at tile 4, tile 1 and tile 7 are equally near.
    check(vec![
        (
            "The first of two that are equally near",
            with_wall(4, vec![up(1, 9), up(7, 11)]),
            0,
            9..17,
        ),
        (
            "The second one, because it is nearer",
            with_wall(4, vec![up(0, 9), up(7, 11)]),
            0,
            11..19,
        ),
        (
            // The wall reaches up to 17. The slope goes from 16 to 18, and blocks at 17 too.
            "The first one, although a slope is nearer",
            with_wall(3, vec![up(1, 9), slope(4)]),
            0,
            9..18,
        ),
        (
            "No level tile, so that only the slope blocks",
            with_wall(3, vec![slope(5)]),
            0,
            17..18,
        ),
    ]);
}

#[test]
fn glass_breaks_from_the_surface_where_it_stands_up_to_its_height() {
    let floors = || (3..5).map(|x| floor(upstairs(x, 0, 1), 9)).collect();
    let map = row(floors(), vec![pane(1, beside(4, 0)), pane(2, beside(4, 1))]);
    for height in 0..=20 {
        let (map, a, b) = with_eyes_at(map.clone(), height);
        let expected: &[u32] = match height {
            0..=7 => &[1],
            9..=16 => &[2],
            _ => &[],
        };
        assert_eq!(shattered_by(&map, a, b, Flight::Line), expected);
    }
}

#[test]
fn a_crate_has_no_lid_and_nothing_inside_it_blocks() {
    // Somebody on a cliff in tile 2 looks down to the east, from a height of 30. This is how high
    // the line is above the edges on the way. The top of the crate is at 12.
    //
    //   Between tiles     2|3   3|4   4|5
    //   Line to tile 4     24    12
    //   Line to tile 5     26    18    10
    //
    // So both get in over the near side, and only the far side stops the line to tile 5.
    let looks_at = |x, obstacles| {
        let map = grid(&row(vec![floor(at(2, 0), 24)], obstacles));
        sees(&map, at(2, 0), at(x, 0))
    };
    assert!(looks_at(4, vec![a_crate(1, at(4, 0), 12)]));
    assert!(!looks_at(5, vec![a_crate(1, at(4, 0), 12)]));
    // One crate on both tiles has no side between them.
    let mut long = a_crate(1, at(4, 0), 12);
    long.tiles.push(at(5, 0));
    assert!(looks_at(5, vec![long]));
    let two = vec![a_crate(1, at(4, 0), 12), a_crate(2, at(5, 0), 12)];
    assert!(!looks_at(5, two));
}

#[test]
fn a_line_through_a_corner_needs_one_of_the_two_ways_around_it() {
    // A line from (1, 1) to (2, 2) goes exactly through the corner. One way around it crosses the
    // edges 0 and 1 through tile (2, 1), and the other one crosses 2 and 3 through tile (1, 2).
    //
    // There are 16 ways to put walls on some of the 4 edges. The bits of `closed` go through all of
    // them: 5 is 0101 in binary, so edge 0 and edge 2 have a wall, and each way has one.
    let edges = [
        edge(2, 1, WEST_EDGE),
        edge(2, 2, NORTH_EDGE),
        edge(1, 2, NORTH_EDGE),
        edge(2, 2, WEST_EDGE),
    ];
    for closed in 0..16_u32 {
        let is_closed = |number: u32| (closed >> number) & 1 == 1;
        let walls = (0..).zip(edges).filter(|&(id, _)| is_closed(id));
        let walls = walls.map(|(id, place)| wall(id, place, HIGH)).collect();
        let map = grid(&field(4, 4, walls));
        let is_blocked = (is_closed(0) || is_closed(1)) && (is_closed(2) || is_closed(3));
        for (a, b) in [(at(1, 1), at(2, 2)), (at(2, 2), at(1, 1))] {
            assert_eq!(is_open(&map, a, b, Flight::Line), !is_blocked, "{closed:b}");
        }
    }
}

#[test]
fn a_side_is_as_high_as_its_middle_up_to_its_corners() {
    // The line goes exactly through the corner in the middle, 6 above level ground. Both slopes
    // there rise away from it, so right at the corner they are 0 high. But the middle of their
    // sides is half as high as they rise: 6 lets the line past, and 7 does not.
    for (rise, seen) in [(12, true), (14, false)] {
        let mut map = field(2, 2, vec![]);
        // The tiles are listed row by row, so number 1 is (1, 0) and number 2 is (0, 1).
        map.tiles[1] = ramp(at(1, 0), 0, NORTH, rise);
        map.tiles[2] = ramp(at(0, 1), 0, 3, rise);
        assert_eq!(sees(&grid(&map), at(0, 0), at(1, 1)), seen);
    }
}

#[test]
fn ground_never_blocks_inside_a_tile() {
    // Somebody on a slope that rises from 0 to 12 toward the east looks to the southeast. The line
    // starts at 12 and is 9 high at the corner. The slope is 12 high there, so the line goes below
    // its surface. That does not count for the ground. What counts is where tiles meet, and the
    // south side is only 6 high.
    let mut map = field(2, 2, vec![]);
    map.tiles[0] = ramp(at(0, 0), 0, EAST, 12);
    assert!(sees(&grid(&map), at(0, 0), at(1, 1)));
    // A floor of the same shape above the ground is in the way.
    map.tiles[0] = floor(at(0, 0), -20);
    map.tiles.push(ramp(upstairs(0, 0, 1), 0, EAST, 12));
    assert!(!sees(&grid(&map), upstairs(0, 0, 1), at(1, 1)));
}

#[test]
fn a_line_does_not_get_through_a_floor_or_exactly_between_two_of_them() {
    // Somebody on the ground (eyes at 6) looks up at somebody on level 1 (eyes at 14), whose floor
    // is 8 high. On the way to tile 2, the line gets to 8 right between tile 0 and tile 1. So it is
    // blocked only if both have a floor. On the way to tile 3, it gets there above tile 1.
    // `sees_up` gets the tiles that have a floor.
    let ground = at(0, 0);
    let sees_up = |x, floors: &[i32]| {
        let up = floors.iter().map(|&x| floor(upstairs(x, 0, 1), 8));
        sees(&grid(&row(up.collect(), vec![])), ground, upstairs(x, 0, 1))
    };
    assert!(!sees_up(2, &[0, 1, 2]));
    assert!(sees_up(2, &[1, 2]));
    assert!(sees_up(2, &[0, 2]));
    assert!(!sees_up(3, &[1, 3]));
    assert!(sees_up(3, &[0, 2, 3]));
    assert!(!sees_up(0, &[0]));
}

#[test]
fn a_line_does_not_slip_between_a_slope_and_what_it_meets() {
    // The line climbs from 6 to 10, and is 8 high at the corner in the middle, where two slopes
    // meet. The first one is 8 high there too, and the line comes from above it. The second one
    // begins at `height`. If that is 8 or more, the line would go on below it. So it would have got
    // from above the ground to below it, through a point where neither slope alone stops it.
    for (height, seen) in [(7, true), (8, false), (9, false)] {
        for ways in [[1, 1], [1, 2], [2, 1], [2, 2]] {
            let mut map = field(4, 4, vec![]);
            let slope = |x, height, up| ramp(at(x, x), height, up, 2);
            map.tiles[15].height = 4;
            map.tiles[5] = slope(1, 6, ways[0]);
            map.tiles[10] = slope(2, height, ways[1]);
            let map = grid(&map);
            assert_eq!(sees(&map, at(0, 0), at(3, 3)), seen, "{height} {ways:?}");
        }
    }
}

#[test]
fn the_two_ends_of_a_ladder_see_each_other_and_nobody_else() {
    // A wall and a low one around the roof hide them from each other.
    let walls = vec![wall(1, beside(1, 0), HIGH), wall(2, beside(1, 1), LOW)];
    let roof = (1..4).map(|x| floor(upstairs(x, 0, 1), 8)).collect();
    let mut map = row(roof, walls);
    let (foot, top) = (at(0, 0), upstairs(1, 0, 1));
    assert!(!sees(&grid(&map), foot, top));
    map.links = vec![Link {
        a: foot,
        b: top,
        kind: "ladder".to_owned(),
        cost: 4,
    }];
    let map = grid(&map);
    assert!(sees(&map, foot, top));
    assert!(!sees(&map, foot, upstairs(2, 0, 1)));
    assert!(!sees(&map, at(1, 0), top));
}

// Somebody stands on `HERE`, with tiles on all sides to lean into. `LOOKOUT` is so high up that
// people there look over every wall. So the straight line is always open, and every way to lean
// gives one more.
const HERE: Position = at(1, 1);
const LOOKOUT: Position = upstairs(8, 1, 1);

fn around(obstacles: Vec<ObstacleData>) -> MapData {
    let mut map = field(9, 3, obstacles);
    map.tiles.push(floor(LOOKOUT, 70));
    map
}

/// List the tiles that somebody on `HERE` leans into to see the lookout, in the order of the lines.
fn leans(map: &MapData) -> Vec<Position> {
    let lines = sight_lines(&grid(map), HERE, LOOKOUT);
    assert_eq!(lines.first(), Some(&(HERE, LOOKOUT)));
    assert!(lines.iter().all(|&(_, end)| end == LOOKOUT));
    lines.iter().skip(1).map(|&(start, _)| start).collect()
}

const TO_THE_NORTH: Position = at(1, 0);
const TO_THE_EAST: Position = at(2, 1);
const TO_THE_SOUTH: Position = at(1, 2);
const TO_THE_WEST: Position = at(0, 1);

#[test]
fn a_unit_leans_around_what_is_beside_it_in_a_fixed_order() {
    let (n, e) = (edge(1, 1, NORTH_EDGE), edge(2, 1, WEST_EDGE));
    let (s, w) = (edge(1, 2, NORTH_EDGE), edge(1, 1, WEST_EDGE));
    let cases: [(&[Edge], &[Position]); 11] = [
        (&[], &[]),
        (&[n], &[TO_THE_WEST, TO_THE_EAST]),
        (&[e], &[TO_THE_SOUTH, TO_THE_NORTH]),
        (&[s], &[TO_THE_EAST, TO_THE_WEST]),
        (&[w], &[TO_THE_NORTH, TO_THE_SOUTH]),
        // Of two walls, the first in the order north, east, south, west comes first. The IDs go by
        // these lists, and do not matter. A wall also keeps people from leaning to its own side.
        (&[e, n], &[TO_THE_WEST, TO_THE_SOUTH]),
        (&[s, e], &[TO_THE_NORTH, TO_THE_WEST]),
        (&[w, s], &[TO_THE_EAST, TO_THE_NORTH]),
        (&[w, n], &[TO_THE_EAST, TO_THE_SOUTH]),
        // Nobody leans into the same tile twice.
        (&[s, n], &[TO_THE_WEST, TO_THE_EAST]),
        (&[w, e], &[TO_THE_SOUTH, TO_THE_NORTH]),
    ];
    for (walls, expected) in cases {
        let walls = (1..).zip(walls);
        let walls = walls.map(|(id, &place)| wall(id, place, HIGH)).collect();
        assert_eq!(leans(&around(walls)), expected);
    }
}

#[test]
fn only_something_high_on_that_side_lets_a_unit_lean() {
    let north = edge(1, 1, NORTH_EDGE);
    // How high the ground to the north is, what stands there, and whether that is enough to lean
    // around.
    let cases = [
        ("A high wall", 0, vec![wall(1, north, HIGH)], true),
        (
            "One that is a little lower",
            0,
            vec![wall(1, north, 7)],
            false,
        ),
        ("A cliff", 8, vec![], false),
        ("A low wall on a rim", 4, vec![wall(1, north, LOW)], false),
        ("A high wall on a rim", 4, vec![wall(1, north, HIGH)], true),
        ("A crate", 0, vec![a_crate(1, TO_THE_NORTH, HIGH)], true),
        (
            "A crate in a dip",
            -2,
            vec![a_crate(1, TO_THE_NORTH, HIGH)],
            false,
        ),
        ("An open door", 0, vec![door(1, north, true)], false),
    ];
    for (what, height, obstacles, does_lean) in cases {
        let map = raise(around(obstacles), |tile| {
            if tile == TO_THE_NORTH { height } else { 0 }
        });
        let expected: &[Position] = if does_lean {
            &[TO_THE_WEST, TO_THE_EAST]
        } else {
            &[]
        };
        assert_eq!(leans(&map), expected, "{what}");
    }
}

#[test]
fn a_unit_leans_only_into_a_free_tile_that_it_could_step_onto() {
    let west = edge(1, 1, WEST_EDGE);
    let check = |what, height, extra: Vec<ObstacleData>, terrain, does_lean| {
        let mut obstacles = vec![wall(1, edge(1, 1, NORTH_EDGE), HIGH)];
        obstacles.extend(extra);
        let mut map = around(obstacles);
        for tile in &mut map.tiles {
            if tile.at == TO_THE_WEST {
                tile.height = height;
                tile.terrain = terrain;
            }
        }
        let expected: &[Position] = if does_lean {
            &[TO_THE_WEST, TO_THE_EAST]
        } else {
            &[TO_THE_EAST]
        };
        assert_eq!(leans(&map), expected, "{what}");
    };
    for (height, does_lean) in [(-3, false), (-2, true), (2, true), (3, false)] {
        check("A step", height, vec![], '.', does_lean);
    }
    check("A wire fence", 0, vec![wall(2, west, 0)], '.', false);
    check("An open door", 0, vec![door(2, west, true)], '.', true);
    check("Water", 0, vec![], '~', false);
    check("A bush", 0, vec![a_crate(2, TO_THE_WEST, LOW)], '.', false);
}

#[test]
fn the_unit_on_the_first_tile_leans_first_and_never_both_at_once() {
    let (a, b) = (at(1, 1), at(6, 1));
    let walls = vec![
        wall(1, edge(6, 1, NORTH_EDGE), HIGH),
        wall(2, edge(1, 1, NORTH_EDGE), HIGH),
    ];
    let map = grid(&field(8, 3, walls));
    let lines = [
        (a, b),
        (at(0, 1), b),
        (at(2, 1), b),
        (a, at(5, 1)),
        (a, at(7, 1)),
    ];
    assert_eq!(sight_lines(&map, a, b), lines);
    assert_eq!(sight_lines(&map, b, a), lines.map(|(from, to)| (to, from)));
}

#[test]
fn a_tile_is_in_view_when_somebody_there_could_lean_out() {
    // In the west there is nothing to lean around. In the east, only somebody right behind the
    // crate can lean.
    let map = grid(&field(9, 5, vec![a_crate(1, at(4, 2), HIGH)]));
    let (a, b) = (at(0, 2), at(5, 2));
    assert_eq!(sight_lines(&map, a, b), [(a, at(5, 1)), (a, at(5, 3))]);
    assert!(sees(&map, a, b));
    assert!(!sees(&map, a, at(6, 2)));
    // The distance counts between the two tiles, although the lines to where they lean are longer
    // than 5.
    for tile in [a, b] {
        let other = if tile == a { b } else { a };
        assert!(visible_from(&map, tile, 5).contains(&other));
        assert!(!visible_from(&map, tile, 4).contains(&other));
    }
}

#[test]
fn a_ceiling_right_below_the_top_of_an_arc_stops_it() {
    // There is a ceiling of one tile above tile `x`. The arc climbs from 6 to 24 above tile 4, by
    // 4.5 for each tile. It is 21.75 high where it gets above that tile and where it leaves it
    // again. So it gets over a ceiling at 21, and one at 24 only touches its top. It passes far
    // below a ceiling near its ends.
    for (x, height, is_free) in [
        (4, 21, true),
        (4, 22, false),
        (4, 23, false),
        (4, 24, true),
        (1, 22, true),
        (7, 22, true),
    ] {
        let mut map = field(9, 1, vec![]);
        map.tiles.push(floor(upstairs(x, 0, 1), height));
        let map = grid(&map);
        assert_eq!(is_open(&map, at(0, 0), at(8, 0), Flight::Arc), is_free);
    }
}

/// This is a mistake that `docs/rules.md#where-both-sim-engines-are-wrong` admits. The test reads
/// that document, and expects the mistake for as long as it is there. Whoever corrects it takes it
/// out there, and turns this into a test of the rule.
#[test]
fn ground_that_is_not_there_blocks_once_a_wall_beside_it_is_gone() {
    let rules = include_str!("../../../docs/rules.md");
    let is_admitted = rules.contains("no ground on either side is destroyed");
    // Two people in a ditch look at each other over a hole with a wall in it. A wall without ground
    // on either side stands as high as the nearest level tile. That one is beside the ditch, 4
    // higher than their eyes. When the wall is gone, nothing should be in the way.
    let mut map = field(6, 2, vec![wall(1, beside(3, 0), HIGH)]);
    map.tiles
        .retain(|tile| ![at(2, 0), at(3, 0)].contains(&tile.at));
    let map = raise(map, |tile| if tile.y == 0 { -10 } else { 0 });
    let mut map = grid(&map);
    assert!(map.destroy(1));
    assert_eq!(sees(&map, at(1, 0), at(4, 0)), !is_admitted);
}
