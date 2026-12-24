//! What each weapon of the squad is good for, with the numbers that it has in the game.

use xpired_engine::data::game;
use xpired_engine::events::{ShotResult, UnitSetup, Weapon};
use xpired_engine::map_data::{HIGH, ObstacleData, WEST_EDGE};

use crate::helpers::{Fight, RULES, alien, at, edge, field, setup, shots, soldier, wall};

const WEAPONS: [&str; 4] = ["Rifle", "Shotgun", "Sniper rifle", "Autocannon"];

fn weapon(name: &str) -> Weapon {
    let units = game().map_or_default(|game| game.units.as_slice());
    let mut weapons = units.iter().map(|unit| &unit.weapon);
    let Some(found) = weapons.find(|weapon| weapon.name == name) else {
        unreachable!("Nobody carries a {name}.");
    };
    found.clone()
}

/// Return the average damage of a shot over open ground, in thousandths. With 1 action left, a
/// weapon that needs 2 does none.
fn harm(name: &str, distance: i32, actions: u32) -> i32 {
    let weapon = weapon(name);
    if actions < weapon.actions {
        return 0;
    }
    let shooter = UnitSetup {
        sight: 9,
        weapon: weapon.clone(),
        ..soldier(1, at(0, 0))
    };
    // Somebody else sees the target, however far away it is.
    let units = vec![
        shooter,
        soldier(2, at(distance, 4)),
        alien(3, at(distance, 0)),
    ];
    let choices = Fight::new(field(24, 5, vec![]), units, &[]).0.choices();
    let mine = choices.iter().find(|choices| choices.unit == 1);
    let shot = mine.and_then(|choices| choices.shots.first());
    shot.map_or(0, |shot| {
        // The average damage in hundredths is (low + high) / 2 × 100. A critical hit adds its
        // damage as often as its chance says. Both are multiplied by the chance to hit, in percent,
        // and that makes ten-thousandths.
        let average = (weapon.damage_low + weapon.damage_high) * 50;
        shot.chance * (average + RULES.critical_damage * shot.critical) / 10
    })
}

fn best(distance: i32, actions: u32) -> Option<&'static str> {
    let harm = |name: &&str| harm(name, distance, actions);
    WEAPONS.into_iter().max_by_key(harm)
}

#[test]
fn each_weapon_is_the_best_choice_somewhere() {
    assert_eq!(best(2, 2), Some("Shotgun"));
    // Whoever has moved cannot fire a sniper rifle any more.
    assert_eq!(best(8, 1), Some("Rifle"));
    assert_eq!(best(8, 2), Some("Sniper rifle"));
    assert_eq!(best(15, 2), Some("Sniper rifle"));
}

#[test]
fn only_the_autocannon_opens_the_way_even_when_it_misses() {
    let mut opened = WEAPONS.to_vec();
    opened.retain(|name| {
        // With so little cover, a roll of 100 is a miss, and not a shot that the wall stops.
        let thin = ObstacleData {
            cover: 1,
            ..wall(1, edge(9, 1, WEST_EDGE), HIGH)
        };
        let shooter = UnitSetup {
            weapon: weapon(name),
            ..soldier(1, at(3, 1))
        };
        let units = vec![shooter, alien(2, at(9, 1))];
        let mut fight = Fight::from_setup(setup(field(12, 3, vec![thin]), units), &[100]);
        let events = fight.shoot(1, 2);
        let results: Vec<_> = shots(&events).iter().map(|shot| shot.result).collect();
        assert_eq!(results, [ShotResult::Miss]);
        fight.wall_hp(1).is_none()
    });
    assert_eq!(opened, ["Autocannon"]);
}
