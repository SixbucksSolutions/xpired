//! What each weapon of the squad is good for, with the numbers that it has in the game.

use xpired_engine::data::game;
use xpired_engine::events::{ShotResult, UnitSetup, Weapon};
use xpired_engine::map_data::{HIGH, LOW, ObstacleData, WEST_EDGE};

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

/// Return how much damage a shot does on average to the low wall that its target hides behind, in
/// hundredths. It fires once for each roll from 1 to 100.
fn wear(name: &str) -> i32 {
    // With this much hp, the wall outlasts any shot.
    let hp = 99;
    let shot = |rolls: &[i32]| {
        let strong = ObstacleData {
            hp,
            ..wall(1, edge(9, 1, WEST_EDGE), LOW)
        };
        let shooter = UnitSetup {
            weapon: weapon(name),
            ..soldier(1, at(3, 1))
        };
        let units = vec![shooter, alien(2, at(9, 1))];
        let mut fight = Fight::new(field(12, 3, vec![strong]), units, rolls);
        let events = fight.shoot(1, 2);
        let chance = shots(&events).first().map_or(0, |shot| shot.chance);
        (chance, hp - fight.wall_hp(1).unwrap_or(0))
    };
    let (chance, _) = shot(&[100]);
    // A hit rolls for a critical one and for its damage too. All of these weapons can do 3.
    let rolls = |roll| {
        if roll <= chance {
            vec![roll, 100, 3]
        } else {
            vec![roll]
        }
    };
    (1..=100).map(|roll| shot(&rolls(roll)).1).sum()
}

/// Return the weapon with the highest score. There is no best one when two share it.
fn best(score: impl Fn(&str) -> i32) -> Option<&'static str> {
    let mut scores = WEAPONS.map(|name| (score(name), name));
    scores.sort_unstable();
    let [.., (second, _), (first, name)] = scores;
    (first > second).then_some(name)
}

#[test]
fn each_weapon_is_the_best_choice_somewhere() {
    let most_harm = |distance, actions| best(|name| harm(name, distance, actions));
    assert_eq!(most_harm(2, 2), Some("Shotgun"));
    // Whoever has moved cannot fire a sniper rifle any more.
    assert_eq!(most_harm(8, 1), Some("Rifle"));
    assert_eq!(most_harm(8, 2), Some("Sniper rifle"));
    assert_eq!(most_harm(15, 2), Some("Sniper rifle"));
    // The autocannon never does the most harm. It is there to break the cover of a target.
    assert_eq!(best(wear), Some("Autocannon"));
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
