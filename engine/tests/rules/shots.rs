//! Shots: the chance to hit, the line they take and what they damage.

use xpired_engine::events::{Event, Order, ShotResult, UnitSetup};
use xpired_engine::map_data::{EXPLOSIONS, HIGH, LOW, NORTH_EDGE, POOR_COVER, WEST_EDGE};

use crate::helpers::{
    Fight, RULES, Shot, a_crate, alien, at, edge, field, raise, setup, shots, soldier, wall,
};

/// Let a soldier in the west fire at an alien this far away in the east, and miss.
fn chance_from(distance: i32, change: impl Fn(&mut UnitSetup)) -> i32 {
    let mut shooter = soldier(1, at(0, 1));
    change(&mut shooter);
    let units = vec![shooter, alien(2, at(distance, 1))];
    let mut fight = Fight::new(field(20, 3, vec![]), units, &[100]);
    fight.shoot(1, 2);
    shots(fight.0.events())
        .first()
        .map_or(0, |shot| shot.chance)
}

#[test]
fn a_weapon_gains_and_loses_with_the_distance() {
    assert_eq!(chance_from(5, |_| ()), 70);
    assert_eq!(chance_from(9, |_| ()), 70);
    assert_eq!(chance_from(3, |_| ()), 82);
    assert_eq!(chance_from(8, |unit| unit.weapon.far = 10), 40);
    assert_eq!(chance_from(5, |unit| unit.weapon.aim = -15), 55);
}

#[test]
fn a_chance_stays_within_its_limits() {
    assert_eq!(chance_from(1, |unit| unit.aim = 90), 95);
    assert_eq!(chance_from(8, |unit| unit.aim = -500), 5);
}

#[test]
fn only_a_storey_of_height_gives_the_bonus() {
    for (height, chance) in [(7, 70), (8, 90)] {
        let map = raise(
            field(12, 3, vec![]),
            |tile| if tile.x < 2 { height } else { 0 },
        );
        let units = vec![soldier(1, at(1, 1)), alien(2, at(8, 1))];
        let mut fight = Fight::new(map, units, &[100]);
        let events = fight.shoot(1, 2);
        assert_eq!(shots(&events).first().map(|shot| shot.chance), Some(chance));
    }
}

#[test]
fn a_roll_right_at_a_limit_counts_as_the_better_result() {
    // Low cover takes the chance down to 50, so the cover stops whatever rolls 51 to 70.
    let cases = [
        (vec![50, 61, 3], ShotResult::Hit),
        (vec![50, 11, 3], ShotResult::Hit),
        (vec![50, 10, 3], ShotResult::Critical),
        (vec![51], ShotResult::Cover),
        (vec![70], ShotResult::Cover),
        (vec![71], ShotResult::Miss),
    ];
    for (rolls, result) in cases {
        let map = field(12, 3, vec![wall(1, edge(8, 1, WEST_EDGE), LOW)]);
        let units = vec![soldier(1, at(1, 1)), alien(2, at(8, 1))];
        let mut fight = Fight::new(map, units, &rolls);
        let events = fight.shoot(1, 2);
        let expected = Shot {
            unit: 1,
            line: (at(1, 1), at(8, 1)),
            chance: 50,
            cover: 20,
            result,
        };
        assert_eq!(shots(&events), [expected], "{rolls:?}");
        let hp = match result {
            ShotResult::Hit => 2,
            ShotResult::Critical => 0,
            ShotResult::Cover | ShotResult::Miss => 5,
        };
        assert_eq!(fight.hp(2), hp);
        // Only the shot that the cover stopped damages it.
        let is_stopped = result == ShotResult::Cover;
        assert_eq!(fight.wall_hp(1), Some(if is_stopped { 4 } else { 6 }));
    }
}

#[test]
fn somebody_without_low_cover_is_flanked_and_easier_to_hit_badly() {
    for (cover, roll, hp) in [(POOR_COVER, 60, 0), (POOR_COVER, 61, 2), (20, 11, 2)] {
        let mut fence = wall(1, edge(8, 1, WEST_EDGE), LOW);
        fence.cover = cover;
        let units = vec![soldier(1, at(1, 1)), alien(2, at(8, 1))];
        let mut fight = Fight::new(field(12, 3, vec![fence]), units, &[1, roll, 3]);
        fight.shoot(1, 2);
        assert_eq!(fight.hp(2), hp, "{cover} and a roll of {roll}");
    }
}

#[test]
fn a_weapon_that_tears_damages_cover_with_every_shot() {
    for rolls in [vec![100], vec![1, 100, 2], vec![60]] {
        let mut shooter = soldier(1, at(1, 1));
        shooter.weapon.tears = true;
        shooter.weapon.cover_damage = 6;
        let map = field(12, 3, vec![wall(1, edge(8, 1, WEST_EDGE), LOW)]);
        let mut fight = Fight::new(map, vec![shooter, alien(2, at(8, 1))], &rolls);
        fight.shoot(1, 2);
        assert_eq!(fight.wall_hp(1), None);
    }
}

#[test]
fn a_shot_does_not_damage_cover_that_only_explosions_break() {
    let mut stone = wall(1, edge(8, 1, WEST_EDGE), LOW);
    stone.toughness = EXPLOSIONS;
    let units = vec![soldier(1, at(1, 1)), alien(2, at(8, 1))];
    let mut fight = Fight::new(field(12, 3, vec![stone]), units, &[60]);
    let events = fight.shoot(1, 2);
    assert_eq!(fight.wall_hp(1), Some(6));
    let is_damage = |event: &Event| matches!(event, Event::ObstacleDamaged { .. });
    assert!(!events.iter().any(is_damage));
}

#[test]
fn a_shooter_leans_out_to_leave_the_target_the_least_cover() {
    // Between the two is a high crate beside the shooter. North of it, the wall in the north of the
    // target is in the way of nothing. South of it, nothing protects the target at all.
    let obstacles = vec![
        a_crate(1, at(2, 3), HIGH),
        wall(2, edge(8, 3, NORTH_EDGE), LOW),
    ];
    let units = vec![soldier(1, at(1, 3)), alien(2, at(8, 3))];
    let mut fight = Fight::new(field(12, 7, obstacles), units, &[100]);
    let events = fight.shoot(1, 2);
    let shot = Shot {
        unit: 1,
        line: (at(1, 4), at(8, 3)),
        chance: 70,
        cover: 0,
        result: ShotResult::Miss,
    };
    assert_eq!(shots(&events), [shot]);
}

#[test]
fn firing_ends_the_turn_of_a_unit_and_uses_ammunition() {
    let units = vec![soldier(1, at(1, 1)), alien(2, at(8, 1))];
    let mut fight = Fight::new(field(12, 3, vec![]), units, &[100]);
    fight.shoot(1, 2);
    let state = fight.0.unit(1).map(|unit| (unit.actions(), unit.ammo()));
    assert_eq!(state, Some((0, 3)));
    let again = fight.refusal(Order::Shoot { unit: 1, target: 2 });
    assert_eq!(again, "Unit 1 has no actions left.");
}

#[test]
fn a_shot_is_refused_with_the_first_reason_against_it() {
    let mut slow = soldier(1, at(1, 1));
    slow.weapon.actions = 2;
    let mut empty = soldier(2, at(1, 2));
    empty.weapon.clip = 0;
    let far = alien(4, at(18, 0));
    let units = vec![slow, empty, soldier(3, at(9, 2)), alien(5, at(8, 1)), far];
    let mut fight = Fight::new(field(20, 3, vec![]), units, &[]);
    let mut shoot = |unit, target| fight.refusal(Order::Shoot { unit, target });
    assert_eq!(shoot(5, 1), "Unit 5 cannot take orders now.");
    assert_eq!(shoot(1, 3), "Unit 3 is not a living enemy.");
    assert_eq!(shoot(1, 9), "Unit 9 is not a living enemy.");
    assert_eq!(shoot(2, 5), "Unit 2 is out of ammunition.");
    // Unit 3 sees it, but Unit 1 is too far away.
    assert_eq!(shoot(1, 4), "Unit 1 has no shot at Unit 4.");
    fight.walk(1, &[at(2, 1)]);
    let tired = fight.refusal(Order::Shoot { unit: 1, target: 5 });
    assert_eq!(tired, "Unit 1 needs 2 actions to fire.");
}

#[test]
fn a_weapon_with_reach_hits_what_only_a_teammate_sees() {
    let mut sniper = soldier(1, at(1, 1));
    sniper.weapon.reach = 17;
    let units = vec![sniper, soldier(3, at(9, 2)), alien(4, at(18, 1))];
    let mut fight = Fight::new(field(20, 3, vec![]), units, &[100]);
    fight.shoot(1, 4);
}

#[test]
fn other_rules_give_other_chances() {
    let units = vec![soldier(1, at(1, 1)), alien(2, at(8, 1))];
    let mut other = setup(field(12, 3, vec![]), units);
    other.rules.highest_chance = 60;
    let mut fight = Fight::from_setup(other, &[100]);
    let events = fight.shoot(1, 2);
    assert_eq!(shots(&events).first().map(|shot| shot.chance), Some(60));
    assert_ne!(RULES.highest_chance, 60);
}
