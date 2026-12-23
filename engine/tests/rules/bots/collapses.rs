//! How a bot keeps out of buildings that are about to fall.

use super::*;

/// Break the hut with the alien in it, and give the turn to the aliens.
fn broken(inside: UnitSetup) -> Fight {
    let mut fight = Fight::new(hut(12), vec![soldier(1, at(0, 4)), inside], &[]);
    fight.throw(1, at(3, 4));
    fight.end_turn();
    fight
}

#[test]
fn a_unit_gets_out_of_a_building_that_is_about_to_collapse() {
    // North and south are equally near, and the north comes first.
    let mut inside = unarmed(alien(9, at(5, 4)));
    inside.speed = 8;
    let (order, why) = ask(&broken(inside), HUNTER);
    assert_eq!(why, "Getting out before the building collapses");
    assert_eq!(end_of(&order), Some(at(5, 3)));
}

#[test]
fn a_unit_goes_as_far_as_one_action_leads() {
    // The ladder is one step away and costs 4, which together is more than one action has.
    let mut above = unarmed(alien(9, upstairs(4, 4, 1)));
    above.speed = 4;
    let (order, why) = ask(&broken(above), HUNTER);
    assert_eq!(why, "Getting out before the building collapses");
    assert_eq!(end_of(&order), Some(upstairs(4, 5, 1)));
}

#[test]
fn a_unit_without_the_time_to_get_out_does_something_else() {
    let mut above = unarmed(alien(9, upstairs(5, 5, 1)));
    above.speed = 2;
    let (_, why) = ask(&broken(above), STUBBORN);
    assert_ne!(why, "Getting out before the building collapses");
}

#[test]
fn nobody_walks_into_such_a_building() {
    let mut outside = unarmed(alien(9, at(11, 5)));
    outside.sight = 3;
    let fight = broken(outside);
    let unsafe_tiles = fight.0.unsafe_tiles();
    let (Order::Move { path, .. }, _) = ask(&fight, HUNTER) else {
        unreachable!("The alien searches for the soldier.");
    };
    assert!(path.iter().all(|tile| !unsafe_tiles.contains(tile)));
}
