use std::collections::{BTreeMap, BTreeSet};
use std::iter::successors;

use xpired_engine::battle::Battle;
use xpired_engine::battle::battlefield::unit::Unit;
use xpired_engine::battle::terrain_grid::Spot;
use xpired_engine::bots::{HUNTER, next_order};
use xpired_engine::choices::UnitChoices;
use xpired_engine::cover::cover_around;
use xpired_engine::events::{Event, Order, ShotResult};
use xpired_engine::map_data::{HIGH, LOW, ObstacleData, Position, WEST_EDGE};
use xpired_engine::paths::neighbors;
use xpired_engine::scenario::new_battle;
use xpired_engine::seed::Seed;

use crate::helpers::{Fight, alien, at, door, edge, field, frag, setup, shots, soldier, wall};

fn closed_front() -> Vec<ObstacleData> {
    vec![
        wall(2, edge(4, 0, WEST_EDGE), HIGH),
        door(1, edge(4, 1, WEST_EDGE), false),
        wall(3, edge(4, 2, WEST_EDGE), HIGH),
    ]
}

#[test]
fn steps_say_what_they_cost_and_what_cover_is_left_after_opening_a_door() {
    let units = vec![soldier(1, at(3, 1)), alien(2, at(7, 1))];
    let fight = Fight::new(field(8, 3, closed_front()), units, &[]);
    let choices = fight.0.choices();
    let step = |to| {
        let mut steps = choices.iter().flat_map(|unit| &unit.steps);
        steps.find(|step| step.to == to).copied()
    };
    let through = step(at(4, 1));
    assert_eq!(
        through.map(|step| (step.before, step.cost)),
        Some((at(3, 1), 3))
    );
    // The door it came through stays open, and so gives no cover from the west.
    assert_eq!(through.map(|step| step.cover), Some([0; 4]));
    assert_eq!(step(at(3, 0)).map(|step| step.cover), Some([0, 40, 0, 0]));
    assert_eq!(step(at(3, 1)), None);
}

#[test]
fn the_chance_that_is_offered_is_the_one_a_shot_has() {
    let map = field(12, 3, vec![wall(1, edge(8, 1, WEST_EDGE), LOW)]);
    let units = vec![soldier(1, at(1, 1)), alien(2, at(8, 1)), alien(3, at(6, 0))];
    let mut fight = Fight::new(map, units, &[100]);
    let choices = fight.0.choices();
    let offered: Vec<_> = choices
        .iter()
        .flat_map(|unit| &unit.shots)
        .map(|shot| (shot.target, shot.chance, shot.critical, shot.flanked))
        .collect();
    // Unit 2 is behind the fence. Unit 3 has no cover, and a critical hit gets 50 more there.
    assert_eq!(offered, [(2, 50, 10, false), (3, 70, 60, true)]);
    let shot = shots(&fight.shoot(1, 2)).first().copied();
    assert_eq!(
        shot.map(|shot| (shot.chance, shot.result)),
        Some((50, ShotResult::Miss))
    );
    let after = fight.0.choices();
    assert!(
        after
            .iter()
            .all(|unit| unit.steps.is_empty() && unit.throws.is_empty())
    );
    fight.end_turn();
    fight.end_turn();
    let next = fight.0.choices();
    assert!(next.iter().all(|unit| unit.reload && unit.ammo == 3));
}

/// Check that what a unit is offered is what the rules allow, no more and no less. This tries every
/// order there is, one after the other, and asks whether it would be allowed.
fn check_offer(battle: &Battle, unit: &UnitChoices) {
    let id = unit.unit;
    let is_allowed = |order: &Order| battle.check(order).is_ok();
    assert_eq!(unit.overwatch, is_allowed(&Order::Overwatch { unit: id }));
    assert_eq!(unit.reload, is_allowed(&Order::Reload { unit: id }));

    let mut targets: Vec<u32> = battle.setup().units.iter().map(|each| each.id).collect();
    targets.sort_unstable();
    targets.retain(|&target| is_allowed(&Order::Shoot { unit: id, target }));
    let offered = unit.shots.iter().map(|shot| shot.target);
    assert_eq!(offered.collect::<Vec<_>>(), targets);

    let mut doors: Vec<u32> = battle
        .grid()
        .obstacles()
        .map(|each| each.data().id)
        .collect();
    doors.retain(|&door| is_allowed(&Order::UseDoor { unit: id, door }));
    doors.sort_unstable();
    assert_eq!(unit.doors, doors);

    let tiles = battle.grid().spots().iter().map(Spot::position);
    let mut tiles: Vec<Position> = tiles.collect();
    tiles.sort_unstable();
    let throws = tiles.iter().copied();
    let throws = throws.filter(|&at| is_allowed(&Order::ThrowGrenade { unit: id, at }));
    assert_eq!(unit.throws, throws.collect::<Vec<_>>());

    let start = battle.unit(id).map(Unit::position);
    let before: BTreeMap<_, _> = unit
        .steps
        .iter()
        .map(|step| (step.to, step.before))
        .collect();
    let walk = |path| Order::Move { unit: id, path };
    for &tile in &tiles {
        if before.contains_key(&tile) {
            // `before` leads from each tile back to the one before it, as far as the start. Turned
            // around, that is a path.
            let way = successors(Some(tile), |at| before.get(at).copied());
            let mut path: Vec<_> = way.collect();
            assert_eq!(path.pop(), start);
            path.reverse();
            assert_eq!(battle.check(&walk(path)), Ok(()));
        } else {
            assert!(!is_allowed(&walk(vec![tile])), "{tile:?}");
        }
    }
}

#[test]
fn a_unit_is_offered_exactly_what_it_may_do() {
    let mut kinds = BTreeSet::new();
    // The second soldier is in the way of the door, except when it uses the door itself.
    let units = vec![
        soldier(1, at(3, 1)),
        soldier(3, at(4, 1)),
        alien(2, at(7, 1)),
    ];
    let mut starts = vec![setup(field(8, 3, closed_front()), units)];
    starts.extend((0..4).filter_map(|seed| new_battle(Seed::from(seed)).ok()));
    assert_eq!(starts.len(), 5);
    for mut start in starts {
        for unit in &mut start.units {
            // The first grenade is the one that would be thrown.
            let mut short = frag();
            short.reach = 4;
            unit.grenades = vec![short, frag()];
        }
        let Ok((mut battle, _)) = Battle::new(start) else {
            unreachable!("The setup is fine.");
        };
        for moment in 0.. {
            if battle.is_over() {
                break;
            }
            let offered = battle.choices();
            if moment % 5 == 0 {
                for unit in &offered {
                    check_offer(&battle, unit);
                    kinds.extend((!unit.shots.is_empty()).then_some("Shots"));
                    kinds.extend((!unit.throws.is_empty()).then_some("Throws"));
                    kinds.extend((!unit.doors.is_empty()).then_some("Doors"));
                    kinds.extend(unit.reload.then_some("Reload"));
                    kinds.extend((unit.actions == 0).then_some("Nothing"));
                }
            }
            let (order, _) = next_order(&battle.view(battle.team_moving()), &HUNTER);
            let Ok(outcome) = battle.submit(order.clone()) else {
                unreachable!("Bots give only orders that are allowed.");
            };
            // The cover that was shown for a tile is the cover there, unless a shot broke it since.
            let is_shot = |event: &Event| matches!(event, Event::ShotFired { .. });
            if let Order::Move { unit, path } = order
                && let Some(here) = battle.unit(unit).map(Unit::position)
                && path.last() == Some(&here)
                && !outcome.events.iter().any(is_shot)
            {
                let mut steps = offered
                    .iter()
                    .filter(|each| each.unit == unit)
                    .flat_map(|each| &each.steps);
                let shown = steps.find(|step| step.to == here).map(|step| step.cover);
                assert_eq!(shown, Some(cover_around(battle.grid(), here)));
            }
        }
    }
    // If one of these never came up, the test would say nothing about it.
    let all = ["Shots", "Throws", "Doors", "Reload", "Nothing"];
    assert_eq!(kinds, all.into());
}

#[test]
fn every_choice_is_a_legal_order_and_every_path_is_offered() {
    let units = vec![
        soldier(1, at(3, 1)),
        soldier(4, at(2, 2)),
        alien(2, at(7, 1)),
        alien(3, at(0, 0)),
    ];
    let fight = Fight::new(field(12, 3, closed_front()), units, &[]);
    for unit in fight.0.choices() {
        let id = unit.unit;
        for tile in unit.throws {
            let order = Order::ThrowGrenade { unit: id, at: tile };
            assert_eq!(fight.0.check(&order), Ok(()));
        }
        for door in unit.doors {
            assert_eq!(fight.0.check(&Order::UseDoor { unit: id, door }), Ok(()));
        }
        for step in &unit.steps {
            let mut path = vec![step.to];
            let mut last = step;
            while let Some(before) = unit.steps.iter().find(|each| each.to == last.before) {
                path.insert(0, before.to);
                last = before;
            }
            assert_eq!(Some(last.before), fight.position(id));
            assert_eq!(fight.0.check(&Order::Move { unit: id, path }), Ok(()));
            assert!(step.cost <= 12);
        }
        // A step farther than what is offered would cost too much, or somebody known is there.
        let is_offered = |tile| unit.steps.iter().any(|step| step.to == tile);
        let known = [at(3, 1), at(2, 2), at(0, 0)];
        for step in &unit.steps {
            for (tile, cost) in neighbors(fight.0.grid(), step.to) {
                assert!(is_offered(tile) || known.contains(&tile) || step.cost + cost > 12);
            }
        }
        assert!(!known.into_iter().any(is_offered));
        assert!(unit.overwatch && !unit.reload);
    }
}
