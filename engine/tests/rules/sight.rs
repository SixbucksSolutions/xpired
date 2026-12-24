//! Who sees whom, who leans, and the order of the lines between two units.
//!
//! `tests/compare_engines.py` asks a third program, which only follows the written rules, about whole
//! maps and about many small ones with everything in them.

use std::ops::Range;

use xpired_engine::battle::terrain_grid::TerrainGrid;
use xpired_engine::map_data::{
    Edge, HIGH, LOW, Link, MapData, NORTH_EDGE, ObstacleData, Position, Tile, WEST_EDGE,
};
use xpired_engine::shots::{Shooter, shot_odds};
use xpired_engine::sight::{Flight, can_see, is_open, shattered_by, sight_lines, visible_from};

use crate::helpers::{
    a_crate, at, door, edge, field, floor, grid, pane, raise, rifle, upstairs, wall,
};

const NORTH: usize = 0;
const EAST: usize = 1;
const EYES: i32 = 6;

/// Say whether two units see each other. That has to be the same in both directions.
fn sees(map: &TerrainGrid, a: Position, b: Position) -> bool {
    let is_seen = can_see(map, a, b);
    assert_eq!(can_see(map, b, a), is_seen, "{a:?} and {b:?}");
    for (from, to) in [(a, b), (b, a)] {
        assert_eq!(sight_lines(map, from, to).is_empty(), !is_seen);
        assert_eq!(visible_from(map, from, 20).contains(&to), is_seen);
    }
    is_seen
}

fn ramp(at: Position, height: i32, up: usize, rise: i32) -> Tile {
    Tile {
        up,
        rise,
        ..floor(at, height)
    }
}

/// Make a row of 8 tiles from west to east, with some tiles in the place of level ground.
///
/// Nobody can lean out there, because nothing is beside the row.
fn row(tiles: Vec<Tile>, obstacles: Vec<ObstacleData>) -> MapData {
    let mut map = field(8, 1, obstacles);
    map.tiles
        .retain(|old| tiles.iter().all(|tile| tile.at != old.at));
    map.tiles.extend(tiles);
    map
}

/// Turn a map around, so that what was in the east is in the south.
fn turned(mut map: MapData) -> MapData {
    let turn = |old: Position| upstairs(old.y, old.x, old.level);
    (map.width, map.height) = (map.height, map.width);
    for tile in &mut map.tiles {
        tile.at = turn(tile.at);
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

/// What is in a row, how high its ground reaches, and at which heights something above it blocks.
type Case = (&'static str, MapData, i32, Range<i32>);

/// Try level lines at every height, from west to east and from north to south.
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
        ("A thin floor", row(vec![up(4, 8)], vec![]), 0, 0..0),
        (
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
    check(vec![
        // The distance counts from tile 4, which is east of the wall.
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
        // What goes through the slope is right above the wall.
        (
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
    // Somebody on a cliff looks down to the east. The line to tile 4 is 12 high at the near side of
    // the crate there. The one to tile 5 is 18 high there, and 10 at the far side.
    let looks_at = |x, obstacles| {
        let map = grid(&row(vec![floor(at(2, 0), 24)], obstacles));
        sees(&map, at(2, 0), at(x, 0))
    };
    assert!(looks_at(4, vec![a_crate(1, at(4, 0), 12)]));
    assert!(!looks_at(5, vec![a_crate(1, at(4, 0), 12)]));
    let mut long = a_crate(1, at(4, 0), 12);
    long.tiles.push(at(5, 0));
    assert!(looks_at(5, vec![long]));
    let two = vec![a_crate(1, at(4, 0), 12), a_crate(2, at(5, 0), 12)];
    assert!(!looks_at(5, two));
}

#[test]
fn a_line_through_a_corner_needs_one_of_the_two_ways_around_it() {
    // One way goes past the first two edges, and the other one past the last two.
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
    // The line is 6 high at the corner. Both slopes rise away from it, so they are only 0 high there.
    for (rise, seen) in [(12, true), (14, false)] {
        let mut map = field(2, 2, vec![]);
        map.tiles[1] = ramp(at(1, 0), 0, NORTH, rise);
        map.tiles[2] = ramp(at(0, 1), 0, 3, rise);
        assert_eq!(sees(&grid(&map), at(0, 0), at(1, 1)), seen);
    }
}

#[test]
fn ground_never_blocks_inside_a_tile() {
    // The line starts at 12 on a slope and is 9 high at the corner. The slope reaches up to 12 there,
    // but the way around the corner past its lower side is open.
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
    // On the way up from 6 to 14, a line to tile 2 is 8 high right between the first two tiles. One
    // to tile 3 gets to that height above tile 1.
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
    // The line falls from 10 to 6. At the corner in the middle it is 8 high, and so is the first
    // slope there. It came from below that one, so it may not go on above the other.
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
    // A wall and another one around the roof hide them from each other.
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

/// The middle of a field, and a lookout so high that somebody on it looks over every wall there.
const HERE: Position = at(1, 1);
const LOOKOUT: Position = upstairs(8, 1, 1);

fn around(obstacles: Vec<ObstacleData>) -> MapData {
    let mut map = field(9, 3, obstacles);
    map.tiles.push(floor(LOOKOUT, 70));
    map
}

/// List where somebody in the middle leans to look at the lookout, in the order of the lines.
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
        // The first one of two walls comes first, whatever their IDs are.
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
    // Nobody in the west can lean, and only somebody right behind the crate can.
    let map = grid(&field(9, 5, vec![a_crate(1, at(4, 2), HIGH)]));
    let (a, b) = (at(0, 2), at(5, 2));
    assert_eq!(sight_lines(&map, a, b), [(a, at(5, 1)), (a, at(5, 3))]);
    assert!(sees(&map, a, b));
    assert!(!sees(&map, a, at(6, 2)));
    // The distance counts between the two tiles, although those lines are longer than 5.
    for tile in [a, b] {
        let other = if tile == a { b } else { a };
        assert!(visible_from(&map, tile, 5).contains(&other));
        assert!(!visible_from(&map, tile, 4).contains(&other));
    }
}

#[test]
fn an_arc_rises_to_a_point_above_the_middle_of_the_way() {
    // The highest wall on each edge that something flies over, from the first edge to the last.
    let highest = |width: i32, target: i32| -> Vec<i32> {
        let is_over = |x, top| {
            let map = field(width, 1, vec![wall(1, beside(x, 0), top)]);
            let end = at(width - 1, 0);
            let map = grid(&raise(map, |tile| if tile == end { target } else { 0 }));
            let is_over = is_open(&map, at(0, 0), end, Flight::Arc);
            assert_eq!(is_open(&map, end, at(0, 0), Flight::Arc), is_over);
            is_over
        };
        let top = |x| (1..40).take_while(|&top| is_over(x, top)).last();
        (1..width).map(|x| top(x).unwrap_or(0)).collect()
    };
    // From 6 up to 24 and down to 6 again. The middle is above a tile, and then above an edge.
    assert_eq!(highest(5, 0), [10, 19, 19, 10]);
    assert_eq!(highest(4, 0), [12, 24, 12]);
    // To a ledge that is 8 high, it goes from 6 up to 32 and down to 14. The last wall is on it.
    assert_eq!(highest(5, 8), [12, 25, 27, 10]);
}

#[test]
fn a_ceiling_right_below_the_top_of_an_arc_stops_it() {
    // It is 21 and three quarters high where it gets above the ceiling and where it leaves it.
    // Above the first tiles, the same ceiling is far from it.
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

#[test]
fn a_shot_takes_the_first_line_with_the_least_cover() {
    let weapon = rifle();
    let shooter = Shooter {
        aim: 70,
        sight: 10,
        weapon: &weapon,
    };
    let odds = |obstacles, start, target| {
        let map = grid(&field(12, 7, obstacles));
        shot_odds(&map, shooter, start, target, false)
    };
    // Both ways around the crate leave the target without cover, and south is the first one.
    let around_a_crate = odds(vec![a_crate(1, at(2, 3), HIGH)], at(1, 3), at(8, 3));
    assert_eq!(
        (around_a_crate.start, around_a_crate.chance),
        (at(1, 4), 70)
    );
    // The low wall south of the target protects it from where the shooter stands, but not from the
    // tile north of there.
    let between_walls = vec![
        wall(1, edge(5, 5, WEST_EDGE), HIGH),
        wall(2, edge(6, 5, WEST_EDGE), HIGH),
        wall(3, edge(8, 5, NORTH_EDGE), LOW),
    ];
    let flanking = odds(between_walls, at(5, 5), at(8, 4));
    assert_eq!((flanking.start, flanking.chance), (at(5, 4), 82));
    // A target that leans out still has the cover around its own tile.
    let wall_beside_it = vec![wall(1, edge(8, 3, WEST_EDGE), HIGH)];
    let leaning = odds(wall_beside_it, at(1, 3), at(8, 3));
    assert_eq!((leaning.start, leaning.end), (at(1, 3), at(8, 2)));
    assert_eq!((leaning.chance, leaning.cover.owner), (30, Some(1)));
    // The distance counts from where the shooter stands. From where it leans, it would be 4 tiles.
    let corner = vec![
        wall(1, edge(6, 5, WEST_EDGE), HIGH),
        wall(2, edge(5, 6, NORTH_EDGE), HIGH),
    ];
    let closer = odds(corner, at(5, 5), at(9, 2));
    assert_eq!((closer.start, closer.chance), (at(5, 4), 70));
}

/// This is the one mistake that `docs/rules.md` admits. Whoever corrects it takes it out there, and
/// turns this into a test of the rule.
#[test]
fn ground_that_is_not_there_blocks_once_a_wall_beside_it_is_gone() {
    let rules = include_str!("../../../docs/rules.md");
    let is_admitted = rules.contains("no ground on either side is destroyed");
    // Two people in a ditch look at each other over a hole with a wall in it. The nearest tile to
    // that wall is beside the ditch, as high as their heads and a little more.
    let mut map = field(6, 2, vec![wall(1, beside(3, 0), HIGH)]);
    map.tiles
        .retain(|tile| ![at(2, 0), at(3, 0)].contains(&tile.at));
    let map = raise(map, |tile| if tile.y == 0 { -10 } else { 0 });
    let mut map = grid(&map);
    assert!(map.destroy(1));
    assert_eq!(sees(&map, at(1, 0), at(4, 0)), !is_admitted);
}
