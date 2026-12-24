//! What shots break on their way. Grenades are in `throws.rs`.

use xpired_engine::events::{Event, ShotResult};
use xpired_engine::map_data::{
    EXPLOSIONS, HIGH, LOW, NORTH_EDGE, ObstacleData, UNBREAKABLE, WEST_EDGE,
};
use xpired_engine::sight::{Flight, shattered_by};

use crate::helpers::{Fight, alien, at, edge, field, grid, pane, shots, soldier, wall};

/// List the obstacles that were damaged, each with the damage and what is left of it.
fn damaged(events: &[Event]) -> Vec<(u32, i32, i32)> {
    let damage = |event: &Event| {
        if let Event::ObstacleDamaged {
            obstacle,
            amount,
            hp,
        } = *event
        {
            Some((obstacle, amount, hp))
        } else {
            None
        }
    };
    events.iter().filter_map(damage).collect()
}

#[test]
fn every_shot_breaks_the_glass_on_its_way_and_it_protects_nobody() {
    // The way of the shot, with the IDs of the panes. The fence, which is 9, is on the same edge as
    // pane 1:
    //
    //   shooter ---- 2, 7 ---- 1, 9 target ---- 5
    let mut tough = pane(1, edge(8, 1, WEST_EDGE));
    tough.hp = 50;
    tough.toughness = UNBREAKABLE;
    let mut fence = wall(9, edge(8, 1, WEST_EDGE), LOW);
    fence.toughness = EXPLOSIONS;
    let glass = vec![
        tough,
        pane(7, edge(4, 1, WEST_EDGE)),
        pane(2, edge(4, 1, WEST_EDGE)),
        pane(5, edge(9, 1, WEST_EDGE)),
    ];
    // Glass gives no cover, so without the fence the chance is 70. The fence gives 20 in the last
    // case.
    for (rolls, cover, result) in [
        (vec![71], 0, ShotResult::Miss),
        (vec![70, 61, 2], 0, ShotResult::Hit),
        (vec![70], 20, ShotResult::Cover),
    ] {
        fence.cover = cover;
        let mut obstacles = glass.clone();
        obstacles.push(fence.clone());
        let units = vec![soldier(1, at(1, 1)), alien(2, at(8, 1))];
        let mut fight = Fight::new(field(12, 3, obstacles), units, &rolls);
        let events = fight.shoot(1, 2);
        let fired: Vec<_> = shots(&events)
            .iter()
            .map(|shot| (shot.cover, shot.result))
            .collect();
        assert_eq!(fired, [(cover, result)]);
        // Two on one edge break in the order of their IDs. All of them take the 50 that the
        // strongest one needs, and pane 5 behind the target is still there.
        assert_eq!(damaged(&events), [(2, 50, 0), (7, 50, 0), (1, 50, 0)]);
    }
}

fn broken_by_a_shot(obstacles: Vec<ObstacleData>) -> Vec<u32> {
    let map = grid(&field(12, 3, obstacles));
    shattered_by(&map, at(1, 1), at(8, 1), Flight::Line)
}

#[test]
fn only_a_wall_that_is_all_glass_breaks() {
    let glass = pane(1, edge(4, 1, WEST_EDGE));
    assert_eq!(broken_by_a_shot(vec![glass.clone()]), [1]);
    let mut window = glass.clone();
    window.height = LOW;
    assert_eq!(broken_by_a_shot(vec![window]), [0_u32; 0]);
    let mut fence = glass;
    fence.glass = false;
    assert_eq!(broken_by_a_shot(vec![fence]), [0_u32; 0]);
}

#[test]
fn a_shot_through_a_corner_takes_the_way_without_glass() {
    // The shot goes exactly through the corner between (1, 1) and (2, 2). It can get around that
    // through (2, 1) or through (1, 2), and each pane is on one of these ways.
    let north_way = pane(5, edge(2, 1, WEST_EDGE));
    let south_way = pane(3, edge(1, 2, NORTH_EDGE));
    let broken = |obstacles| {
        let map = grid(&field(4, 4, obstacles));
        shattered_by(&map, at(1, 1), at(2, 2), Flight::Line)
    };
    assert_eq!(broken(vec![north_way.clone()]), [0_u32; 0]);
    assert_eq!(broken(vec![south_way.clone()]), [0_u32; 0]);
    assert_eq!(broken(vec![north_way.clone(), south_way.clone()]), [3, 5]);
    // A closed way does not count, so the shot has to take the one with glass.
    let closed = wall(1, edge(1, 2, NORTH_EDGE), HIGH);
    assert_eq!(broken(vec![north_way, closed]), [5]);
}
