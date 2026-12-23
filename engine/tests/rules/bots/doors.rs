//! How a bot deals with a door that somebody holds.

use super::*;

#[test]
fn a_unit_behind_a_door_goes_through_it() {
    for temper in [CAREFUL, HUNTER] {
        let units = vec![soldier(1, at(3, 1)), alien(2, at(11, 0))];
        let fight = Fight::new(field(12, 3, front()), units, &[]);
        let (order, _) = ask(&fight, temper);
        let Order::Move { path, .. } = order else {
            unreachable!("There is nothing else to do.");
        };
        assert_eq!(path.first(), Some(&at(4, 1)));
    }
}

#[test]
fn a_unit_tries_a_held_door_once_a_turn() {
    let units = vec![soldier(1, at(3, 1)), alien(2, at(4, 1))];
    let mut fight = Fight::new(field(12, 3, front()), units, &[]);
    let blocked = Event::DoorBlocked { unit: 1, door: 1 };
    // Nobody knows of the alien yet.
    assert_eq!(follow(&mut fight, HUNTER), "Searching for the enemy");
    assert_eq!(
        fight
            .0
            .events()
            .iter()
            .filter(|&event| *event == blocked)
            .count(),
        1
    );
    let waiting = "Waiting for whoever holds the door";
    assert_eq!(follow(&mut fight, HUNTER), waiting);
    assert_eq!(follow(&mut fight, HUNTER), "Everyone has acted");
    fight.end_turn();
    let attempt = Order::Move {
        unit: 1,
        path: vec![at(4, 1)],
    };
    assert_eq!(ask(&fight, HUNTER), (attempt, "Trying the door".to_owned()));
    // From farther away, it walks up to the door and stops there.
    fight.walk(1, &[at(2, 1), at(1, 1)]);
    let (order, why) = ask(&fight, HUNTER);
    assert_eq!(end_of(&order), Some(at(3, 1)));
    assert_eq!(why, "Heading for an enemy's last known position");
}
