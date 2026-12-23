//! Which target a bot fires at, and when it waits instead.

use super::*;

fn target_among(aliens: Vec<UnitSetup>) -> Option<u32> {
    let mut units = vec![unarmed(soldier(1, at(0, 1)))];
    units.extend(aliens);
    let fight = Fight::new(field(12, 3, vec![]), units, &[]);
    let (Order::Shoot { target, .. }, _) = ask(&fight, STUBBORN) else {
        return None;
    };
    Some(target)
}

#[test]
fn the_best_chance_comes_first_and_then_the_fewest_hp_and_the_lowest_id() {
    let with_hp = |id, tile, hp| {
        let mut unit = alien(id, tile);
        unit.hp = hp;
        unit
    };
    let (north, south) = (at(8, 0), at(8, 2));
    assert_eq!(
        target_among(vec![with_hp(5, north, 4), with_hp(4, south, 4)]),
        Some(4)
    );
    assert_eq!(
        target_among(vec![with_hp(5, north, 3), with_hp(4, south, 4)]),
        Some(5)
    );
    // Someone 3 tiles away is easier to hit.
    assert_eq!(
        target_among(vec![with_hp(5, at(3, 1), 9), with_hp(4, south, 1)]),
        Some(5)
    );
}

#[test]
fn a_shot_needs_the_lowest_chance_of_the_temper() {
    for (aim, expected) in [
        (25, "Best shot available, 25%"),
        (24, "No good shot, waiting for one"),
    ] {
        let mut shooter = unarmed(soldier(1, at(0, 1)));
        shooter.aim = aim;
        let units = vec![shooter, alien(2, at(8, 1))];
        let fight = Fight::new(field(12, 3, vec![]), units, &[]);
        assert_eq!(ask(&fight, STUBBORN).1, expected);
    }
}

#[test]
fn whoever_tears_cover_apart_goes_first() {
    let mut heavy = unarmed(soldier(3, at(0, 0)));
    heavy.weapon.tears = true;
    let units = vec![
        unarmed(soldier(1, at(0, 1))),
        heavy,
        unarmed(soldier(2, at(0, 2))),
        alien(9, at(8, 1)),
    ];
    let mut fight = Fight::new(field(12, 3, vec![]), units, &[100, 100, 100]);
    let mut shooters = Vec::new();
    while let (Order::Shoot { unit, target }, _) = ask(&fight, STUBBORN) {
        shooters.push(unit);
        fight.shoot(unit, target);
    }
    assert_eq!(shooters, [3, 1, 2]);
    let done = (Order::EndTurn {}, "Everyone has acted".to_owned());
    assert_eq!(ask(&fight, STUBBORN), done);
}

#[test]
fn an_empty_weapon_is_loaded_unless_it_never_holds_anything() {
    let mut single = unarmed(soldier(1, at(0, 1)));
    single.weapon.clip = 1;
    let units = vec![single.clone(), alien(2, at(8, 1))];
    let mut fight = Fight::new(field(12, 3, vec![]), units, &[100]);
    follow(&mut fight, STUBBORN);
    fight.end_turn();
    fight.end_turn();
    let reload = (Order::Reload { unit: 1 }, "Out of ammunition".to_owned());
    assert_eq!(ask(&fight, STUBBORN), reload);

    single.weapon.clip = 0;
    let units = vec![single, alien(2, at(8, 1))];
    let other = Fight::new(field(12, 3, vec![]), units, &[]);
    assert_eq!(ask(&other, STUBBORN).0, Order::EndTurn {});
}

#[test]
fn two_squads_that_wait_for_a_good_shot_do_not_wait_forever() {
    let picky = Temper {
        lowest_shot: 101,
        ..STUBBORN
    };
    let units = vec![unarmed(soldier(1, at(0, 1))), alien(2, at(9, 1))];
    let mut long = setup(field(12, 3, vec![]), units);
    long.max_turns = 20;
    let mut fight = Fight::from_setup(long, &[]);
    for turn in 1..=16 {
        assert_eq!(fight.0.turn(), turn);
        let expected = if turn > 15 {
            "Closing in for a better shot"
        } else {
            "No good shot, waiting for one"
        };
        assert_eq!(ask(&fight, picky).1, expected);
        fight.end_turn();
        fight.end_turn();
    }
}
