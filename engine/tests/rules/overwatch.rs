//! Who fires at somebody that moves, and when.

use xpired_engine::battle::battlefield::unit::Unit;
use xpired_engine::events::{Event, Order, ShotResult, TeamId};
use xpired_engine::map_data::{HIGH, WEST_EDGE};

use crate::helpers::{Fight, alien, at, door, edge, field, shots, soldier, wall};

const fn overwatch(unit: u32) -> Order {
    Order::Overwatch { unit }
}

#[test]
fn a_watcher_fires_once_at_a_reduced_chance_that_is_never_critical() {
    let units = vec![soldier(1, at(1, 1)), alien(2, at(9, 1))];
    // A roll for a hit and one for the damage, and none for a critical hit in between.
    let mut fight = Fight::new(field(12, 3, vec![]), units, &[49, 2]);
    fight.give(overwatch(1));
    fight.end_turn();
    let events = fight.walk(2, &[at(8, 1), at(7, 1)]);
    let fired = shots(&events);
    assert_eq!(fired.len(), 1);
    // 70% of 70.
    assert_eq!(fired.first().map(|shot| shot.chance), Some(49));
    assert_eq!(fired.first().map(|shot| shot.result), Some(ShotResult::Hit));
    // It walks on.
    assert_eq!(fight.position(2), Some(at(7, 1)));
    assert_eq!(fight.hp(2), 3);
}

#[test]
fn watchers_fire_in_the_order_of_their_ids_until_the_target_is_dead() {
    let mut weak = alien(9, at(9, 1));
    weak.hp = 2;
    let units = vec![
        soldier(3, at(1, 0)),
        soldier(1, at(1, 1)),
        soldier(2, at(1, 2)),
        weak,
        alien(8, at(11, 1)),
    ];
    let mut fight = Fight::new(field(12, 3, vec![]), units, &[100, 1, 2]);
    for unit in [3, 2, 1] {
        fight.give(overwatch(unit));
    }
    fight.end_turn();
    let events = fight.walk(9, &[at(8, 1), at(7, 1)]);
    let who: Vec<u32> = shots(&events).iter().map(|shot| shot.unit).collect();
    assert_eq!(who, [1, 2]);
    assert_eq!(fight.position(9), Some(at(8, 1)));
    let watching = fight.0.unit(3).map(Unit::is_on_overwatch);
    assert_eq!(watching, Some(true));
}

#[test]
fn overwatch_ends_when_the_next_turn_of_its_team_starts() {
    let units = vec![soldier(1, at(1, 1)), alien(2, at(9, 1))];
    let mut fight = Fight::new(field(12, 3, vec![]), units, &[]);
    fight.give(overwatch(1));
    let watching = |fight: &Fight| fight.0.unit(1).map(Unit::is_on_overwatch);
    assert_eq!(watching(&fight), Some(true));
    fight.end_turn();
    assert_eq!(watching(&fight), Some(true));
    fight.end_turn();
    assert_eq!(watching(&fight), Some(false));
}

#[test]
fn nobody_fires_at_somebody_who_stays_out_of_view() {
    // The alien starts beside the end of a wall, and its first step leads behind the wall.
    let ids = (1..).zip(0..5);
    let screen = ids.map(|(id, y)| wall(id, edge(6, y, WEST_EDGE), HIGH));
    let units = vec![soldier(1, at(1, 1)), alien(2, at(6, 5))];
    let mut fight = Fight::new(field(12, 6, screen.collect()), units, &[]);
    assert!(fight.0.known(TeamId::Soldiers).spotted().contains(&2));
    fight.give(overwatch(1));
    fight.end_turn();
    let events = fight.walk(2, &[at(7, 4)]);
    assert!(events.contains(&Event::UnitLost {
        team: TeamId::Soldiers,
        unit: 2
    }));
}

#[test]
fn a_watcher_fires_when_a_door_opens_and_a_dead_unit_does_not_go_through() {
    let closed = door(1, edge(6, 1, WEST_EDGE), false);
    let mut obstacles = vec![closed];
    for (id, y) in [(2, 0), (3, 2)] {
        obstacles.push(wall(id, edge(6, y, WEST_EDGE), HIGH));
    }
    let mut weak = alien(2, at(6, 1));
    weak.hp = 1;
    let units = vec![soldier(1, at(1, 1)), weak, alien(3, at(11, 0))];
    let mut fight = Fight::new(field(12, 3, obstacles), units, &[1, 2]);
    fight.give(overwatch(1));
    fight.end_turn();
    let events = fight.walk(2, &[at(5, 1)]);
    let is_step = |event: &Event| matches!(event, Event::UnitMoved { .. });
    assert!(!events.iter().any(is_step));
    assert_eq!(fight.position(2), Some(at(6, 1)));
    assert_eq!(fight.hp(2), 0);
}

#[test]
fn nobody_fires_at_somebody_who_opens_a_door_without_moving() {
    let units = vec![soldier(1, at(1, 1)), alien(2, at(6, 1))];
    let map = field(12, 3, vec![door(1, edge(6, 1, WEST_EDGE), false)]);
    let mut fight = Fight::new(map, units, &[]);
    fight.give(overwatch(1));
    fight.end_turn();
    fight.give(Order::UseDoor { unit: 2, door: 1 });
    assert_eq!(fight.hp(2), 5);
}
