//! Doors: who can use them, and what is in their way.

use xpired_engine::battle::unit::Unit;
use xpired_engine::events::{Event, Order, Side, UNKNOWN_UNIT};
use xpired_engine::grid::Obstacle;
use xpired_engine::map_data::{HIGH, NORTH_EDGE, ObstacleData, WEST_EDGE};

use crate::helpers::{Fight, a_crate, alien, at, door, edge, field, soldier, wall};

const fn use_door(unit: u32, door: u32) -> Order {
    Order::UseDoor { unit, door }
}

/// Close off the east of a map that is 3 tiles high, with a door in the middle.
fn front(is_open: bool) -> Vec<ObstacleData> {
    vec![
        wall(2, edge(4, 0, WEST_EDGE), HIGH),
        door(1, edge(4, 1, WEST_EDGE), is_open),
        wall(3, edge(4, 2, WEST_EDGE), HIGH),
    ]
}

#[test]
fn walking_through_a_door_opens_it_before_the_step() {
    let units = vec![soldier(1, at(3, 1)), alien(2, at(7, 1))];
    let mut fight = Fight::new(field(8, 3, front(false)), units, &[]);
    assert!(fight.0.known(Side::Soldiers).spotted().is_empty());
    let events = fight.walk(1, &[at(4, 1)]);
    let place = |wanted: &Event| events.iter().position(|event| event == wanted);
    let opened = place(&Event::DoorUsed {
        unit: 1,
        door: 1,
        is_open: true,
    });
    let spotted = place(&Event::UnitSpotted {
        side: Side::Soldiers,
        unit: 2,
    });
    let moved = place(&Event::UnitMoved {
        unit: 1,
        to: at(4, 1),
    });
    assert!(opened.is_some() && opened < spotted && spotted < moved);
    assert_eq!(fight.0.unit(1).map(Unit::actions), Some(1));
}

#[test]
fn a_unit_beside_a_door_can_open_and_close_it_from_both_sides() {
    let units = vec![
        soldier(1, at(3, 1)),
        soldier(4, at(4, 1)),
        alien(2, at(7, 1)),
    ];
    let mut fight = Fight::new(field(8, 3, front(false)), units, &[]);
    // Unit 4 stands where the door swings, but whoever uses it is never in the way.
    let blocked = "The door cannot move, because something is in its way.";
    assert_eq!(fight.refusal(use_door(1, 1)), blocked);
    fight.give(use_door(4, 1));
    assert_eq!(
        fight.0.grid().obstacle(1).and_then(Obstacle::is_open),
        Some(true)
    );
    fight.give(use_door(4, 1));
    assert_eq!(
        fight.0.grid().obstacle(1).and_then(Obstacle::is_open),
        Some(false)
    );
    let nothing = fight.refusal(use_door(1, 2));
    assert_eq!(nothing, "Unit 1 is not beside a door with the ID 2.");
}

#[test]
fn an_obstacle_where_a_door_swings_holds_it() {
    let mut obstacles = front(false);
    obstacles.push(a_crate(4, at(4, 1), HIGH));
    let units = vec![soldier(1, at(3, 1)), alien(2, at(7, 1))];
    let mut fight = Fight::new(field(8, 3, obstacles), units, &[]);
    let blocked = "The door cannot move, because something is in its way.";
    assert_eq!(fight.refusal(use_door(1, 1)), blocked);
}

#[test]
fn an_unseen_unit_holds_a_door_and_both_learn_where_the_other_is() {
    let units = vec![soldier(1, at(3, 1)), alien(2, at(4, 1))];
    for is_walking in [true, false] {
        let mut fight = Fight::new(field(8, 3, front(false)), units.clone(), &[]);
        let events = if is_walking {
            fight.walk(1, &[at(4, 1)])
        } else {
            fight.give(use_door(1, 1))
        };
        let expected = [
            Event::DoorBlocked { unit: 1, door: 1 },
            Event::UnitRevealed {
                side: Side::Aliens,
                unit: 1,
                at: at(3, 1),
            },
            Event::UnitRevealed {
                side: Side::Soldiers,
                unit: 2,
                at: at(4, 1),
            },
        ];
        assert_eq!(events.get(1..), Some(expected.as_slice()));
        // The aliens do not know who it is.
        let told = fight.0.known(Side::Aliens).events();
        let blocked = Event::DoorBlocked {
            unit: UNKNOWN_UNIT,
            door: 1,
        };
        assert!(told.contains(&blocked));
        let known = fight.0.known(Side::Soldiers).last_known();
        assert_eq!(known.get(&2), Some(&at(4, 1)));
        assert_eq!(fight.position(1), Some(at(3, 1)));
        assert_eq!(fight.0.unit(1).map(Unit::actions), Some(1));
    }
}

#[test]
fn doors_are_listed_by_their_ids_whatever_their_place_in_the_map() {
    let obstacles = vec![
        door(9, edge(1, 1, WEST_EDGE), false),
        door(4, edge(1, 2, NORTH_EDGE), true),
        door(7, edge(1, 1, WEST_EDGE), false),
        door(5, edge(2, 1, WEST_EDGE), false),
    ];
    let mut map = field(4, 3, obstacles);
    for obstacle in &mut map.obstacles {
        obstacle.swings_into = None;
    }
    let units = vec![soldier(1, at(1, 1)), alien(2, at(3, 1))];
    let mut fight = Fight::new(map, units, &[]);
    let doors = fight.0.choices().into_iter().map(|unit| unit.doors);
    assert_eq!(doors.collect::<Vec<_>>(), [[4, 5, 7, 9]]);
    let events = fight.walk(1, &[at(0, 1)]);
    let used = events.iter().filter_map(|event| {
        let Event::DoorUsed { door, .. } = event else {
            return None;
        };
        Some(*door)
    });
    assert_eq!(used.collect::<Vec<_>>(), [7, 9]);
}
