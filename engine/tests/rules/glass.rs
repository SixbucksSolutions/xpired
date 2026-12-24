//! What shots and grenades break on their way.

use xpired_engine::events::{Event, ShotResult};
use xpired_engine::map_data::{
    EXPLOSIONS, HIGH, LOW, NORTH_EDGE, ObstacleData, UNBREAKABLE, WEST_EDGE,
};
use xpired_engine::sight::{Flight, shattered_by};

use crate::helpers::{
    Fight, alien, at, edge, field, floor, grid, pane, raise, shots, soldier, upstairs, wall,
};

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
    let mut tough = pane(1, edge(8, 1, WEST_EDGE));
    tough.hp = 50;
    tough.toughness = UNBREAKABLE;
    let mut fence = wall(9, edge(8, 1, WEST_EDGE), LOW);
    fence.toughness = EXPLOSIONS;
    let glass = vec![
        tough,
        // Two on one edge break in the order of their IDs.
        pane(7, edge(4, 1, WEST_EDGE)),
        pane(2, edge(4, 1, WEST_EDGE)),
        // This one is behind the target.
        pane(5, edge(9, 1, WEST_EDGE)),
    ];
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
        // All of them take what the strongest one needs.
        assert_eq!(damaged(&events), [(2, 50, 0), (7, 50, 0), (1, 50, 0)]);
    }
}

/// List what a shot along a row of level ground breaks.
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
    let north_way = pane(5, edge(2, 1, WEST_EDGE));
    let south_way = pane(3, edge(1, 2, NORTH_EDGE));
    let broken = |obstacles| {
        let map = grid(&field(4, 4, obstacles));
        shattered_by(&map, at(1, 1), at(2, 2), Flight::Line)
    };
    assert_eq!(broken(vec![north_way.clone()]), [0_u32; 0]);
    assert_eq!(broken(vec![south_way.clone()]), [0_u32; 0]);
    assert_eq!(broken(vec![north_way.clone(), south_way.clone()]), [3, 5]);
    // A closed way does not count.
    let closed = wall(1, edge(1, 2, NORTH_EDGE), HIGH);
    assert_eq!(broken(vec![north_way, closed]), [5]);
}

#[test]
fn glass_reaches_up_from_where_it_stands() {
    // Eyes are 6 above the ground, and glass is 8 high.
    for (height, broken) in [
        (-3, vec![]),
        (-2, vec![]),
        (-1, vec![1]),
        (6, vec![1]),
        (7, vec![]),
    ] {
        let map = raise(field(9, 1, vec![pane(1, edge(4, 0, WEST_EDGE))]), |tile| {
            if (2..6).contains(&tile.x) { height } else { 0 }
        });
        let found = shattered_by(&grid(&map), at(0, 0), at(8, 0), Flight::Line);
        assert_eq!(found, broken, "On ground that is {height} high");
    }
}

#[test]
fn a_grenade_flies_over_glass_when_it_can_and_breaks_it_when_it_cannot() {
    let glass = || field(12, 1, vec![pane(1, edge(4, 0, WEST_EDGE))]);
    let units = vec![soldier(1, at(1, 0)), alien(2, at(11, 0))];
    let mut fight = Fight::new(glass(), units.clone(), &[]);
    fight.throw(1, at(8, 0));
    assert_eq!(fight.wall_hp(1), Some(1));

    // A ceiling above the thrower stops the arc.
    let mut inside = glass();
    let roof = (0..4).map(|x| floor(upstairs(x, 0, 1), 8));
    inside.tiles.extend(roof);
    let mut other = Fight::new(inside, units, &[]);
    let events = other.throw(1, at(8, 0));
    assert_eq!(other.wall_hp(1), None);
    let broken = Event::ObstacleDamaged {
        obstacle: 1,
        amount: 1,
        hp: 0,
    };
    assert_eq!(events.get(1), Some(&broken));
}
