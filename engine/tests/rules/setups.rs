//! Setups that make no sense are refused, and nothing in one makes the engine panic.

use proptest::prelude::*;
use xpired_engine::battle::Battle;
use xpired_engine::events::{BattleSetup, Order};
use xpired_engine::rules::Rules;

use crate::helpers::{Fight, alien, at, field, floor, frag, hut, setup, soldier, upstairs};

fn plain() -> BattleSetup {
    let mut plain = setup(hut(8), vec![soldier(1, at(0, 0)), alien(2, at(7, 7))]);
    plain.rules.version = 1;
    plain
}

fn error(change: impl Fn(&mut BattleSetup)) -> String {
    let mut changed = plain();
    change(&mut changed);
    let battle = Battle::new(changed);
    battle.map_or_else(|error| error.to_string(), |_| "It is fine.".to_owned())
}

#[test]
fn a_bad_setup_is_an_error_that_says_what_is_wrong() {
    type Change = fn(&mut BattleSetup);
    let changes: [(Change, &str); 13] = [
        (|_| (), "It is fine."),
        (|setup| setup.max_turns = 0, "at least one turn"),
        (|setup| setup.units.truncate(1), "At least two teams need"),
        (|setup| setup.units[1].id = 1, "its own ID"),
        (|setup| setup.units[1].id = 0, "cannot have the ID 0"),
        (|setup| setup.units[1].position = at(0, 0), "its own tile"),
        (
            |setup| setup.units[1].position = at(9, 0),
            "cannot stand at (9, 0, 0)",
        ),
        (|setup| setup.units[0].hp = 0, "0 as its hp"),
        (|setup| setup.units[0].aim = 2_000_000_000, "as its aim"),
        (
            |setup| setup.units[0].weapon.damage_low = 5,
            "as its damage_low",
        ),
        (|setup| setup.rules.fall_height = 0, "fall_height of 0"),
        (
            |setup| setup.rules.lowest_chance = 96,
            "lowest_chance of 96",
        ),
        (|setup| setup.rules.throw_height = 5, "throw_height of 5"),
    ];
    for (change, message) in changes {
        let found = error(change);
        assert!(found.contains(message), "{found} does not say {message}");
    }
}

#[test]
fn a_building_can_only_fall_where_there_is_room_to_land() {
    let mut full = plain();
    full.map = field(2, 1, vec![]);
    full.map.structures = hut(8).structures;
    for building in &mut full.map.structures {
        building.tiles = vec![at(0, 0), at(1, 0), upstairs(0, 0, 1), upstairs(1, 0, 1)];
        building.obstacles.clear();
        building.links.clear();
        building.supports.clear();
        building.needs = 0;
    }
    let roof = [0, 1].map(|x| floor(upstairs(x, 0, 1), 8));
    full.map.tiles.extend(roof);
    full.units = vec![soldier(1, at(0, 0)), alien(2, at(1, 0))];
    assert_eq!(Battle::new(full.clone()).err(), None);
    full.units.push(alien(3, upstairs(0, 0, 1)));
    let error = Battle::new(full)
        .map(|_| ())
        .map_err(|error| error.to_string());
    let expected = "The ground needs room for everybody, in case a building falls.";
    assert_eq!(error, Err(expected.to_owned()));
}

/// Read a set of rules in which one number, counted from the first, is another one.
fn with_number(place: usize, number: i64) -> Option<Rules> {
    let mut rules = serde_json::to_value(plain().rules).ok()?;
    let value = rules.as_object_mut()?.values_mut().nth(place)?;
    *value = number.into();
    serde_json::from_value(rules).ok()
}

proptest! {
    #[test]
    fn no_number_in_a_setup_makes_the_engine_panic(
        place in 0..29_usize,
        number in prop_oneof![-3..30_i64, 900..1_100_i64, 9_000..11_000_i64, any::<i32>().prop_map(i64::from)],
        aim in any::<i32>(),
        reach in any::<u32>(),
        x in any::<i32>(),
        seed in any::<[u8; 32]>(),
    ) {
        let mut changed = plain();
        changed.seed = seed.into();
        if let Some(rules) = with_number(place, number) {
            changed.rules = rules;
        }
        let mut wide = frag();
        wide.reach = reach;
        wide.blast = reach;
        wide.wall_blast = reach;
        if let [first, second] = changed.units.as_mut_slice() {
            first.aim = aim.rem_euclid(2_001) - 1_000;
            first.sight = reach;
            first.speed = reach;
            first.weapon.near = aim.rem_euclid(2_001) - 1_000;
            first.weapon.reach = reach;
            first.grenades = vec![wide];
            second.position = upstairs(4, 4, 1);
        }
        if let Ok((mut battle, _)) = Battle::new(changed) {
            let orders = [
                Order::Move { unit: 1, path: vec![at(1, 0), at(x, x)] },
                Order::Shoot { unit: 1, target: x.unsigned_abs() },
                Order::ThrowGrenade { unit: 1, at: at(x, 1) },
                Order::UseDoor { unit: 1, door: x.unsigned_abs() },
                Order::Shoot { unit: 1, target: 2 },
                Order::EndTurn {},
                Order::EndTurn {},
                Order::ThrowGrenade { unit: 1, at: at(3, 4) },
                Order::EndTurn {},
                Order::EndTurn {},
            ];
            for order in orders {
                let before = battle.orders().len();
                let is_legal = battle.submit(order).is_ok_and(|outcome| !outcome.events.is_empty());
                prop_assert_eq!(is_legal, battle.orders().len() > before);
                prop_assert!(battle.choices().len() < 2);
            }
        }
    }
}

#[test]
fn a_recorded_battle_runs_again_exactly() {
    let units = vec![soldier(1, at(0, 4)), alien(2, at(7, 4))];
    let mut fight = Fight::new(hut(8), units, &[]);
    fight.throw(1, at(3, 4));
    fight.end_turn();
    fight.end_turn();
    let again = Battle::replay(fight.0.setup().clone(), fight.0.orders().to_vec());
    assert_eq!(again.as_ref().map(|(_, outcomes)| outcomes), Ok(&fight.1));
    for team in fight.0.teams() {
        let view = |battle: &Battle| format!("{:?}", battle.view(team));
        let same = again.as_ref().map(|(battle, _)| view(battle));
        assert_eq!(same, Ok(view(&fight.0)));
    }
}
