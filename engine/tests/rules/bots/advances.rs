//! How a bot closes in on an enemy.

use super::*;

/// Put a soldier in the west of a long map. Nobody sees the alien in the east.
fn far_apart(soldiers: Vec<UnitSetup>) -> Fight {
    let mut units = soldiers;
    units.push(alien(9, at(29, 1)));
    Fight::new(field(30, 3, vec![]), units, &[])
}

#[test]
fn a_careful_unit_moves_once_and_a_hunter_twice() {
    for (temper, second) in [
        (CAREFUL, "Covering the others"),
        (HUNTER, "Searching for the enemy"),
    ] {
        let mut unit = soldier(1, at(1, 1));
        unit.speed = 4;
        let mut fight = far_apart(vec![unit]);
        assert_eq!(follow(&mut fight, temper), "Searching for the enemy");
        assert_eq!(ask(&fight, temper).1, second);
    }
}

#[test]
fn a_sniper_follows_only_when_the_others_are_too_far_ahead() {
    let behind = "Covering the others from behind";
    for (friend, expected) in [(6, behind), (7, "Searching for the enemy")] {
        let units = vec![sniper(soldier(1, at(1, 1))), soldier(2, at(friend, 1))];
        let mut fight = far_apart(units);
        assert_eq!(ask(&fight, HUNTER).1, expected);
        fight.give(Order::EndTurn {});
    }
    // Another sniper does not scout ahead.
    let units = vec![sniper(soldier(1, at(1, 1))), sniper(soldier(2, at(2, 1)))];
    assert_eq!(ask(&far_apart(units), HUNTER).1, "Searching for the enemy");
}

#[test]
fn a_weapon_is_slow_only_when_it_takes_all_actions_of_the_rules() {
    let units = vec![
        sniper(soldier(1, at(1, 1))),
        soldier(2, at(3, 1)),
        alien(9, at(29, 1)),
    ];
    let mut other = setup(field(30, 3, vec![]), units);
    other.rules.actions_per_turn = 3;
    let fight = Fight::from_setup(other, &[]);
    assert_eq!(ask(&fight, CAREFUL).1, "Searching for the enemy");
}

#[test]
fn lasting_cover_makes_up_for_a_detour_and_a_closed_door_does_not() {
    // One action leads to (5, 1), and the goal is straight ahead in the east. (5, 2) is also in
    // reach, and 2 farther away.
    let stop = |obstacle: Option<ObstacleData>| {
        let mut unit = soldier(1, at(1, 1));
        unit.speed = 9;
        unit.sight = 3;
        let units = vec![unit, alien(9, at(29, 1))];
        let map = field(30, 3, obstacle.into_iter().collect());
        end_of(&ask(&Fight::new(map, units, &[]), HUNTER).0)
    };
    assert_eq!(stop(None), Some(at(5, 1)));
    // High cover is worth 3. Low cover and a door are worth 2, and then both tiles are equal.
    let place = edge(6, 2, WEST_EDGE);
    assert_eq!(stop(Some(wall(1, place, HIGH))), Some(at(5, 2)));
    assert_eq!(stop(Some(wall(1, place, LOW))), Some(at(5, 1)));
    assert_eq!(stop(Some(door(1, place, false))), Some(at(5, 1)));
}

#[test]
fn a_bot_goes_to_where_an_enemy_was_last_known_to_be() {
    let screen = (1..).zip(0..3);
    let screen = screen.map(|(id, y)| wall(id, edge(4, y, WEST_EDGE), HIGH));
    let units = vec![soldier(1, at(1, 0)), alien(2, at(4, 4))];
    let mut fight = Fight::new(field(8, 6, screen.collect()), units, &[]);
    fight.end_turn();
    fight.walk(2, &[at(4, 3), at(4, 2), at(4, 1)]);
    fight.end_turn();
    let known = fight.0.known(TeamId::Soldiers).last_known();
    assert_eq!(known.get(&2), Some(&at(4, 1)));
    let (order, why) = ask(&fight, HUNTER);
    assert_eq!(why, "Heading for an enemy's last known position");
    assert!(end_of(&order).is_some_and(|tile| tile.y > 0));
}
