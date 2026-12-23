//! What shots and grenades break on their way.

use xpired_engine::events::Event;
use xpired_engine::map_data::{EXPLOSIONS, HIGH, LOW, NORTH_EDGE, UNBREAKABLE, WEST_EDGE};
use xpired_engine::sight::{Flight, shattered_by};

use crate::helpers::{
    Fight, a_crate, alien, at, edge, field, floor, grid, pane, raise, soldier, upstairs, wall,
};

#[test]
fn every_shot_breaks_the_glass_on_its_way_and_it_protects_nobody() {
    let mut thick = pane(1, edge(8, 1, WEST_EDGE));
    thick.hp = 50;
    thick.toughness = UNBREAKABLE;
    let map = field(12, 3, vec![thick, pane(2, edge(4, 1, WEST_EDGE))]);
    let units = vec![soldier(1, at(1, 1)), alien(2, at(8, 1))];
    let mut fight = Fight::new(map, units, &[71]);
    let events = fight.shoot(1, 2);
    // It gets to the second pane first. Both take what the stronger one needs.
    let broken = |obstacle| Event::ObstacleDamaged {
        obstacle,
        amount: 50,
        hp: 0,
    };
    let damage: Vec<&Event> = events
        .iter()
        .filter(|event| matches!(event, Event::ObstacleDamaged { .. }))
        .collect();
    assert_eq!(damage, [&broken(2), &broken(1)]);
}

#[test]
fn only_a_wall_that_is_all_glass_breaks() {
    let mut window = pane(1, edge(4, 1, WEST_EDGE));
    window.height = LOW;
    let fence = wall(2, edge(5, 1, WEST_EDGE), 0);
    let map = grid(&field(12, 3, vec![window, fence]));
    let broken = shattered_by(&map, at(1, 1), at(8, 1), Flight::Line);
    assert_eq!(broken, [0_u32; 0]);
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
        (0, vec![1]),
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

#[test]
fn cover_that_was_glass_on_the_way_breaks_only_once() {
    let mut tinted = pane(1, edge(8, 1, WEST_EDGE));
    tinted.cover = 20;
    let units = vec![soldier(1, at(1, 1)), alien(2, at(8, 1))];
    let mut fight = Fight::new(field(12, 3, vec![tinted]), units, &[60]);
    let events = fight.shoot(1, 2);
    let is_damage = |event: &&Event| matches!(event, Event::ObstacleDamaged { .. });
    assert_eq!(events.iter().filter(is_damage).count(), 1);
}

#[test]
fn a_blast_that_glass_does_not_stop_still_needs_a_way_around_a_wall() {
    let mut stone = a_crate(1, at(4, 1), HIGH);
    stone.toughness = EXPLOSIONS;
    stone.hp = 100;
    let units = vec![soldier(1, at(1, 1)), alien(2, at(5, 1)), alien(3, at(3, 2))];
    let mut fight = Fight::new(field(12, 3, vec![stone]), units, &[]);
    fight.throw(1, at(3, 1));
    assert_eq!((fight.hp(2), fight.hp(3)), (5, 2));
}
