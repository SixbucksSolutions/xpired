//! When a bot throws a grenade, and where.

use super::*;

fn throw_at(units: Vec<UnitSetup>) -> Option<Position> {
    let fight = Fight::new(field(12, 7, vec![]), units, &[]);
    let (Order::ThrowGrenade { unit: 1, at }, _) = ask(&fight, STUBBORN) else {
        return None;
    };
    Some(at)
}

#[test]
fn a_grenade_is_for_two_enemies_or_for_one_that_dies() {
    let thrower = || soldier(1, at(1, 3));
    let mut weak = alien(8, at(7, 3));
    assert_eq!(throw_at(vec![thrower(), weak.clone()]), None);
    let pair = vec![thrower(), weak.clone(), alien(9, at(7, 4))];
    assert_eq!(throw_at(pair), Some(at(7, 3)));
    weak.hp = 3;
    assert_eq!(throw_at(vec![thrower(), weak]), Some(at(7, 3)));
}

#[test]
fn a_grenade_is_better_than_a_poor_shot() {
    for (aim, expected) in [(45, None), (44, Some(at(7, 3)))] {
        let mut thrower = soldier(1, at(1, 3));
        thrower.aim = aim;
        assert_eq!(throw_at(vec![thrower, alien(8, at(7, 3))]), expected);
    }
}

#[test]
fn it_goes_where_it_does_the_most_and_then_to_the_lowest_id() {
    let thrower = || soldier(1, at(1, 3));
    // Each of the first two hurts both.
    let equal = vec![thrower(), alien(9, at(6, 3)), alien(8, at(7, 3))];
    assert_eq!(throw_at(equal), Some(at(7, 3)));
    // Only the one in the middle hurts all three.
    let row = vec![
        thrower(),
        alien(7, at(5, 1)),
        alien(8, at(5, 5)),
        alien(9, at(5, 3)),
    ];
    assert_eq!(throw_at(row), Some(at(5, 3)));
}

#[test]
fn it_never_hurts_the_own_squad() {
    for (friend, expected) in [(at(6, 5), None), (at(6, 6), Some(at(6, 3)))] {
        let units = vec![
            soldier(1, at(1, 3)),
            unarmed(soldier(2, friend)),
            alien(8, at(6, 3)),
            alien(9, at(7, 4)),
        ];
        let mut fight = Fight::new(field(12, 7, vec![]), units, &[]);
        // The friend has nothing left to do, so that only the thrower is asked.
        fight.give(Order::Overwatch { unit: 2 });
        let (order, _) = ask(&fight, STUBBORN);
        let place = if let Order::ThrowGrenade { at, .. } = order {
            Some(at)
        } else {
            None
        };
        assert_eq!(place, expected);
    }
}
