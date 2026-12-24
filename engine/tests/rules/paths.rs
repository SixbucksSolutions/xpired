use std::collections::BTreeMap;

use xpired_engine::battle::terrain_grid::Spot;
use xpired_engine::map_data::{
    Edge, HIGH, LOW, Link, MapData, NORTH_EDGE, Position, STOREY, Tile, WEST_EDGE,
};
use xpired_engine::paths::{Stop, neighbors, reach};
use xpired_engine::seed::Seed;
use xpired_engine::seeded_random::{Purpose, SeededRandom};

use crate::helpers::{a_crate, at, door, edge, field, floor, grid, pane, raise, upstairs, wall};

const DIAGONALS: [(i32, i32); 4] = [(1, -1), (1, 1), (-1, 1), (-1, -1)];

/// Return what a step costs, or None if there is no way. That has to be the same in both
/// directions.
fn cost(map: &MapData, start: Position, end: Position) -> Option<u32> {
    let ground = grid(map);
    let step = |a, b| {
        let mut around = neighbors(&ground, a).into_iter();
        around.find_map(|(tile, cost)| (tile == b).then_some(cost))
    };
    let there = step(start, end);
    assert_eq!(step(end, start), there, "From {end:?} back to {start:?}");
    there
}

fn made_of(terrain: char, tiles: &[Position], mut map: MapData) -> MapData {
    for tile in map.tiles.iter_mut().filter(|tile| tiles.contains(&tile.at)) {
        tile.terrain = terrain;
    }
    map
}

fn with_ladder(a: Position, b: Position, mut map: MapData) -> MapData {
    let kind = "ladder".to_owned();
    map.links.push(Link {
        a,
        b,
        kind,
        cost: 4,
    });
    map
}

/// Lay out one row of tiles that rise toward the east, each with its height and how much it rises.
fn slopes(tiles: &[(i32, i32)]) -> MapData {
    let mut map = field(4, 1, vec![]);
    let places = (0..).zip(tiles);
    let tiles = places.map(|(x, &(height, rise))| Tile {
        up: 1,
        rise,
        ..floor(at(x, 0), height)
    });
    map.tiles = tiles.collect();
    map
}

#[test]
fn what_is_between_two_tiles_and_how_high_they_are_decide_the_cost_of_a_step() {
    let west = edge(1, 0, WEST_EDGE);
    // For each of them, what a step costs when one tile is 0, 2, 3, 4 or 5 higher than the other
    // one.
    let cases = [
        (
            "Nothing",
            vec![],
            [Some(2), Some(2), Some(3), Some(3), None],
        ),
        (
            "A low wall",
            vec![wall(1, west, LOW)],
            [Some(3), Some(3), None, None, None],
        ),
        (
            "A closed door",
            vec![door(1, west, false)],
            [Some(3), Some(3), None, None, None],
        ),
        (
            "An open door",
            vec![door(1, west, true)],
            [Some(2), Some(2), Some(3), Some(3), None],
        ),
        ("A high wall", vec![wall(1, west, HIGH)], [None; 5]),
        ("A glass wall", vec![pane(1, west)], [None; 5]),
        (
            "A low wall beside a glass wall",
            vec![wall(1, west, LOW), pane(2, west)],
            [None; 5],
        ),
    ];
    for (what, things, expected) in cases {
        for (height, expected) in [0, 2, 3, 4, 5].into_iter().zip(expected) {
            let flat = field(2, 1, things.clone());
            // Raise or lower the first tile or the second one.
            for (x, sign) in [(0, 1), (1, 1), (0, -1), (1, -1)] {
                let step = raise(
                    flat.clone(),
                    |tile| {
                        if tile.x == x { height * sign } else { 0 }
                    },
                );
                let found = cost(&step, at(0, 0), at(1, 0));
                assert_eq!(found, expected, "{what} at a step of {height}");
            }
        }
    }
}

#[test]
fn a_slope_leads_up_to_what_is_too_high_to_climb() {
    let hill = slopes(&[(0, 0), (0, 4), (4, 4), (8, 0)]);
    for x in 0..3 {
        assert_eq!(cost(&hill, at(x, 0), at(x + 1, 0)), Some(2));
    }
    // Only the two sides that meet count. Here the top of a slope meets the ground, which is a step
    // of 4 down. In `steep` it is one of 8.
    let ramp = slopes(&[(0, 0), (0, 4), (0, 0)]);
    assert_eq!(cost(&ramp, at(1, 0), at(2, 0)), Some(3));
    let steep = slopes(&[(0, 0), (0, 8), (0, 0)]);
    assert_eq!(cost(&steep, at(0, 0), at(1, 0)), Some(2));
    assert_eq!(cost(&steep, at(1, 0), at(2, 0)), None);
}

#[test]
fn the_harder_ground_of_the_two_tiles_is_added_to_every_kind_of_step() {
    let mut map = field(4, 2, vec![wall(1, edge(3, 0, WEST_EDGE), LOW)]);
    for terrain in &mut map.terrain {
        match terrain.name.as_str() {
            "mud" => terrain.cost = 5,
            "grass" => terrain.cost = 1,
            _ => {}
        }
    }
    map.tiles.push(floor(upstairs(0, 0, 1), STOREY));
    let top = upstairs(0, 0, 1);
    let map = made_of('m', &[at(2, 0), at(0, 1)], map);
    let map = with_ladder(at(0, 1), top, map);
    let steps = [
        (at(0, 0), at(1, 0), 2 + 1),
        (at(1, 0), at(2, 0), 2 + 5),
        (at(2, 0), at(3, 0), 3 + 5),
        (at(1, 1), at(2, 0), 3 + 5),
        (at(0, 1), top, 4 + 5),
    ];
    for (start, end, expected) in steps {
        assert_eq!(cost(&map, start, end), Some(expected));
    }
}

#[test]
fn nobody_walks_into_water_or_an_obstacle_or_off_a_floor() {
    let pond = made_of('~', &[at(1, 0)], field(2, 1, vec![]));
    assert_eq!(neighbors(&grid(&pond), at(0, 0)), []);
    let crates = field(2, 1, vec![a_crate(1, at(1, 0), LOW)]);
    assert_eq!(neighbors(&grid(&crates), at(0, 0)), []);
    // This roof is as high as the ground beside it, and still on another level.
    let mut roof = field(2, 1, vec![]);
    roof.tiles.push(floor(upstairs(0, 0, 1), 0));
    assert_eq!(neighbors(&grid(&roof), upstairs(0, 0, 1)), []);
}

#[test]
fn a_ladder_leads_up_a_cliff_and_only_to_a_tile_that_is_free() {
    let cliff = raise(field(2, 1, vec![]), |tile| tile.x * HIGH);
    let climb = with_ladder(at(0, 0), at(1, 0), cliff);
    assert_eq!(cost(&climb, at(0, 0), at(1, 0)), Some(4));
    let mut blocked = climb;
    blocked.obstacles.push(a_crate(1, at(1, 0), LOW));
    assert_eq!(neighbors(&grid(&blocked), at(0, 0)), []);
}

/// List the tiles around the corner of a diagonal step from (1, 1), in a circle.
fn around_the_corner(dx: i32, dy: i32) -> [Position; 4] {
    // For a step to the southeast:
    //
    //   0 1     0: the start, 2: the end
    //   3 2     1 and 3: the two tiles beside the step
    [at(1, 1), at(1 + dx, 1), at(1 + dx, 1 + dy), at(1, 1 + dy)]
}

#[test]
fn a_diagonal_step_needs_both_tiles_beside_it_and_all_four_edges() {
    for (dx, dy) in DIAGONALS {
        let circle = around_the_corner(dx, dy);
        let [start, beside, end, ahead] = circle;
        let edges = [
            Edge::beside(start, dx, 0),
            Edge::beside(beside, 0, dy),
            Edge::beside(ahead, dx, 0),
            Edge::beside(start, 0, dy),
        ];
        let step = |map: &MapData| cost(map, start, end);
        assert_eq!(step(&field(3, 3, vec![])), Some(3));
        for place in edges {
            assert_eq!(step(&field(3, 3, vec![wall(1, place, LOW)])), None);
            assert_eq!(step(&field(3, 3, vec![door(1, place, false)])), None);
            assert_eq!(step(&field(3, 3, vec![door(1, place, true)])), Some(3));
        }
        for tile in [beside, ahead] {
            let crates = vec![a_crate(1, tile, LOW)];
            assert_eq!(step(&field(3, 3, crates)), None);
            let pond = made_of('~', &[tile], field(3, 3, vec![]));
            assert_eq!(step(&pond), None);
        }
        // The four heights go around the corner, beginning at each of the tiles in turn. With 0, 1,
        // 2 and 3, each is only 1 higher than the last one, and the only step that is too high is
        // that from 3 back to 0. So this shows that none of the four edges is left out.
        for first in 0..4 {
            let spiral = |heights: [i32; 4]| {
                let place = |tile| circle.iter().position(|&each| each == tile);
                raise(field(3, 3, vec![]), |tile| {
                    place(tile).map_or(0, |place| heights[(place + first) % 4])
                })
            };
            assert_eq!(step(&spiral([0, 1, 2, 2])), Some(3));
            assert_eq!(step(&spiral([0, 1, 2, 3])), None);
        }
    }
}

fn stop_at(map: &MapData, start: Position, tile: Position) -> Option<Stop> {
    let mut stops = reach(&grid(map), start, None, &[]).into_iter();
    stops.find(|stop| stop.tile == tile)
}

#[test]
fn of_equally_cheap_paths_the_cheapest_tile_before_counts_and_then_the_first_one() {
    let expect = |tile, cost, before| {
        let previous = Some(before);
        Some(Stop {
            tile,
            cost,
            previous,
        })
    };
    // There is a way around the pond on each side, and both tiles before the last one cost 6.
    let pond = made_of('~', &[at(1, 1)], field(3, 3, vec![]));
    let around = stop_at(&pond, at(0, 0), at(2, 2));
    assert_eq!(around, expect(at(2, 2), 8, at(1, 2)));
    // A straight step (2) and a diagonal one (3) cost 5 in any order. The tile after the straight
    // one is cheaper to get to. So it counts, although the other one, (1, 0), comes first by
    // position.
    let open = stop_at(&field(3, 3, vec![]), at(2, 1), at(0, 0));
    assert_eq!(open, expect(at(0, 0), 5, at(1, 1)));
}

/// Make a map at random. The same seed always gives the same one, so a test that fails will fail
/// again.
fn rough(seed: u32) -> MapData {
    let mut random = SeededRandom::new(Seed::from(seed), Purpose::Map);
    let mut map = field(7, 7, vec![]);
    for tile in &mut map.tiles {
        // Half of the ground is level, and the rest is 2, 3, 4 or 8 high.
        tile.height = match random.roll(0, 7) {
            0..=3 => 0,
            4 => 2,
            5 => 3,
            6 => 4,
            _ => HIGH,
        };
        tile.terrain = match random.roll(0, 6) {
            0 => '~',
            1 | 2 => 'm',
            _ => '.',
        };
    }
    for id in 1..=16 {
        let axis = if id % 2 == 0 { WEST_EDGE } else { NORTH_EDGE };
        let place = edge(random.roll(0, 6), random.roll(0, 6), axis);
        map.obstacles.push(match random.roll(0, 2) {
            0 => wall(id, place, LOW),
            1 => wall(id, place, HIGH),
            _ => door(id, place, false),
        });
    }
    for _ in 0..2 {
        let mut end = || at(random.roll(0, 6), random.roll(0, 6));
        map = with_ladder(end(), end(), map);
    }
    map
}

#[test]
fn every_path_is_the_cheapest_one_there_is() {
    // `reach` uses Dijkstra's algorithm. This checks its answers without a second search, because
    // right ones can be told from how they fit together. Whoever gets to a tile comes from a tile
    // beside it. So the cheapest way to a tile costs as much as the best of these: the cheapest way
    // to a tile beside it, plus one step. That is enough, because every step costs something. So
    // following the tiles back gets cheaper each time, and has to end at the start.
    let (mut compared, mut ties) = (0, 0);
    for seed in 0..12 {
        let ground = grid(&rough(seed));
        for start in ground.spots().iter().map(Spot::position) {
            let stops = reach(&ground, start, None, &[]);
            // For each tile, every last step to it: what the whole way costs, what the way to the
            // tile before costs, and which tile that is. Sorting these puts the one first that
            // counts, ties included.
            let mut ways: BTreeMap<Position, Vec<(u32, u32, Position)>> = BTreeMap::new();
            for stop in &stops {
                for (tile, step) in neighbors(&ground, stop.tile) {
                    let way = (stop.cost + step, stop.cost, stop.tile);
                    ways.entry(tile).or_default().push(way);
                }
            }
            ways.remove(&start);
            let mut expected = vec![(start, 0, None)];
            for (tile, mut before) in ways {
                before.sort_unstable();
                if let Some(&(cost, _, first)) = before.first() {
                    expected.push((tile, cost, Some(first)));
                    compared += 1;
                    let is_tie = before.get(1).is_some_and(|second| second.0 == cost);
                    ties += u32::from(is_tie);
                }
            }
            expected.sort_unstable();
            let found = stops.iter();
            let found = found.map(|stop| (stop.tile, stop.cost, stop.previous));
            assert_eq!(found.collect::<Vec<_>>(), expected);
        }
    }
    // If hardly any tile had two equally cheap ways, this would not show much about ties.
    assert!(compared > 5_000 && ties > 500, "{compared} and {ties}");
}

#[test]
fn a_search_stops_at_its_limit_and_at_tiles_to_avoid() {
    let row = grid(&field(5, 1, vec![]));
    let last = |budget, avoid: &[Position]| {
        let stops = reach(&row, at(0, 0), budget, avoid);
        stops.last().map(|stop| stop.tile)
    };
    assert_eq!(last(None, &[]), Some(at(4, 0)));
    assert_eq!(last(Some(4), &[]), Some(at(2, 0)));
    assert_eq!(last(Some(5), &[]), Some(at(2, 0)));
    assert_eq!(last(None, &[at(2, 0)]), Some(at(1, 0)));
    assert_eq!(last(None, &[at(9, 9)]), Some(at(4, 0)));
}
