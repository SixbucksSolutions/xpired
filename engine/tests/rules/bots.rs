//! What a bot does with what its team knows, and which of several equal choices it takes.

mod advances;
mod collapses;
mod doors;
mod grenades;
mod positions;
mod searches;
mod shots;

use xpired_engine::battle::Battle;
use xpired_engine::bots::{CAREFUL, HUNTER, Temper, next_order, play};
use xpired_engine::events::{Event, Order, TeamId, UnitSetup};
use xpired_engine::map_data::{HIGH, LOW, MapData, ObstacleData, Position, WEST_EDGE};

use crate::helpers::{
    Fight, alien, at, door, edge, field, floor, frag, hut, setup, soldier, upstairs, wall,
};

/// Somebody who never leaves for a better tile.
const STUBBORN: Temper = Temper {
    move_gain: 1_000,
    ..HUNTER
};

/// Ask a bot for the next order of the active team, and check that the rules allow it.
fn ask(fight: &Fight, temper: Temper) -> (Order, String) {
    let battle = &fight.0;
    let (order, why) = next_order(&battle.view(battle.team_moving()), &temper);
    assert_eq!(battle.check(&order), Ok(()), "{order:?}");
    (order, why)
}

/// Let a bot give the next order, and return why it gave that one.
fn follow(fight: &mut Fight, temper: Temper) -> String {
    let (order, why) = ask(fight, temper);
    fight.give(order);
    why
}

/// Return where an order leads, if it is a move.
fn end_of(order: &Order) -> Option<Position> {
    let Order::Move { path, .. } = order else {
        return None;
    };
    path.last().copied()
}

fn unarmed(mut unit: UnitSetup) -> UnitSetup {
    unit.grenades.clear();
    unit
}

/// Give somebody a weapon that takes a whole turn to fire.
fn sniper(mut unit: UnitSetup) -> UnitSetup {
    unit.weapon.actions = 2;
    unarmed(unit)
}

/// Close off the east of a map that is 3 tiles high, with a door in the middle.
fn front() -> Vec<ObstacleData> {
    vec![
        wall(2, edge(4, 0, WEST_EDGE), HIGH),
        door(1, edge(4, 1, WEST_EDGE), false),
        wall(3, edge(4, 2, WEST_EDGE), HIGH),
    ]
}

#[test]
fn two_bots_play_a_battle_to_its_end_and_a_replay_agrees() {
    let units = vec![
        soldier(1, at(0, 0)),
        soldier(2, at(1, 0)),
        alien(3, at(11, 11)),
        alien(4, at(10, 11)),
    ];
    let Ok((mut battle, start)) = Battle::new(setup(hut(12), units)) else {
        unreachable!("The setup is fine.");
    };
    let Ok(steps) = play(&mut battle) else {
        unreachable!("Bots only give orders that are allowed.");
    };
    assert!(battle.is_over());
    let mut outcomes = vec![start];
    outcomes.extend(steps.into_iter().map(|(outcome, _)| outcome));
    let again = Battle::replay(battle.setup().clone(), battle.orders().to_vec());
    assert_eq!(again.map(|(_, outcomes)| outcomes), Ok(outcomes));
    // There is nothing left to play.
    assert_eq!(play(&mut battle), Ok(Vec::new()));
}

#[test]
fn a_bot_does_not_know_of_somebody_unseen() {
    let order = |tile| {
        let mut unit = soldier(1, at(0, 1));
        unit.grenades = vec![frag(); 2];
        let units = vec![unit, alien(2, tile)];
        let map = field(12, 3, front());
        ask(&Fight::new(map, units, &[]), CAREFUL)
    };
    assert_eq!(order(at(4, 1)), order(at(11, 2)));
}
