//! What is remembered of a view is what a fresh look shows.

use std::collections::BTreeSet;

use xpired_engine::battle::Battle;
use xpired_engine::battle::battlefield::unit::Unit;
use xpired_engine::events::{BattleSetup, Order, TeamId};
use xpired_engine::map_data::{HIGH, LOW, NORTH_EDGE, Position, WEST_EDGE};
use xpired_engine::seed::Seed;
use xpired_engine::seeded_random::{Purpose, SeededRandom};
use xpired_engine::sight::visible_from;

use crate::helpers::{alien, at, door, edge, frag, hut, pane, setup, soldier, wall};

/// Put doors, glass and walls around the hut, and people who can take a lot.
fn crowded() -> BattleSetup {
    let mut map = hut(12);
    map.obstacles.extend([
        door(10, edge(4, 4, NORTH_EDGE), false),
        door(11, edge(5, 6, NORTH_EDGE), true),
        pane(12, edge(5, 4, NORTH_EDGE)),
        pane(13, edge(8, 5, WEST_EDGE)),
        wall(14, edge(2, 3, NORTH_EDGE), LOW),
        wall(15, edge(3, 7, WEST_EDGE), HIGH),
    ]);
    let mut units = vec![
        soldier(1, at(1, 4)),
        soldier(2, at(4, 7)),
        soldier(3, at(4, 5)),
        alien(4, at(9, 5)),
        alien(5, at(5, 3)),
        alien(6, at(10, 9)),
    ];
    for unit in &mut units {
        unit.hp = 40;
        unit.grenades = vec![frag(); 3];
    }
    setup(map, units)
}

/// Pick any order that the choices of the active team allow.
fn pick(battle: &Battle, random: &mut SeededRandom) -> Order {
    let mut orders = vec![Order::EndTurn {}];
    for choices in battle.choices() {
        let unit = choices.unit;
        let from = battle.unit(unit).map(Unit::position);
        let near = choices
            .steps
            .iter()
            .filter(|step| Some(step.before) == from);
        orders.extend(near.map(|step| Order::Move {
            unit,
            path: vec![step.to],
        }));
        orders.extend(choices.shots.iter().map(|shot| Order::Shoot {
            unit,
            target: shot.target,
        }));
        let throws = choices.throws.iter().step_by(9);
        orders.extend(throws.map(|&at| Order::ThrowGrenade { unit, at }));
        orders.extend(
            choices
                .doors
                .iter()
                .map(|&door| Order::UseDoor { unit, door }),
        );
    }
    let last = i32::try_from(orders.len()).unwrap_or(1) - 1;
    let chosen = usize::try_from(random.roll(0, last)).unwrap_or(0);
    orders.swap_remove(chosen)
}

#[test]
fn every_remembered_view_is_what_a_fresh_look_shows() {
    let (mut compared, mut changes) = (0, 0);
    for seed in 0..12 {
        let mut random = SeededRandom::new(Seed::from(seed), Purpose::Map);
        let Ok((mut battle, _)) = Battle::new(crowded()) else {
            unreachable!("The setup is fine.");
        };
        for _ in 0..60 {
            let obstacles = battle.grid().obstacles().count();
            let order = pick(&battle, &mut random);
            assert!(battle.is_over() || battle.submit(order).is_ok());
            changes += usize::from(battle.grid().obstacles().count() < obstacles);
            let mut seen = [BTreeSet::new(), BTreeSet::new()];
            for unit in battle.units() {
                let sight = unit.setup().sight;
                let fresh = |from: Position| visible_from(battle.grid(), from, sight);
                if let Some((from, tiles)) = battle.remembered_view(unit.id()) {
                    assert_eq!(tiles, fresh(from), "Unit {} in battle {seed}", unit.id());
                    compared += 1;
                }
                let [soldiers, aliens] = &mut seen;
                let team = if battle.team_of(unit.id()) == Some(TeamId::Soldiers) {
                    soldiers
                } else {
                    aliens
                };
                team.extend(fresh(unit.position()));
            }
            for (team, tiles) in battle.teams().into_iter().zip(seen) {
                if !battle.is_over() {
                    assert!(tiles.iter().eq(battle.known(team).sight()));
                }
            }
        }
    }
    assert!(
        compared > 1_000 && changes > 20,
        "{compared} views and {changes} changes"
    );
}
