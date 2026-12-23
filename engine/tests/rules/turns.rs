//! Turns, moves, reloading and the end of a battle.

use xpired_engine::battle::Battle;
use xpired_engine::battle::battlefield::unit::Unit;
use xpired_engine::events::{EndReason, Event, Order, TeamId};
use xpired_engine::map_data::{LOW, WEST_EDGE};

use crate::helpers::{Fight, alien, at, edge, field, setup, soldier, wall};

#[test]
fn both_teams_take_turns_until_time_runs_out() {
    let units = vec![soldier(1, at(0, 0)), alien(2, at(3, 0))];
    let mut short = setup(field(4, 1, vec![]), units);
    short.max_turns = 2;
    let mut fight = Fight::from_setup(short, &[]);
    let started = |turn, team| Event::TurnStarted { turn, team };
    assert_eq!(fight.end_turn().last(), Some(&started(1, TeamId::Aliens)));
    assert_eq!(fight.end_turn().last(), Some(&started(2, TeamId::Soldiers)));
    fight.end_turn();
    let end = Event::BattleEnded {
        winner: None,
        reason: EndReason::TurnLimit,
        turn: 2,
    };
    assert_eq!(fight.end_turn().last(), Some(&end));
    assert!(fight.0.is_over());
    assert_eq!(fight.refusal(Order::EndTurn {}), "The battle is over.");
    assert_eq!(fight.0.choices(), []);
}

#[test]
fn the_team_with_somebody_left_wins() {
    let mut weak = alien(2, at(6, 0));
    weak.hp = 2;
    let units = vec![soldier(1, at(0, 0)), weak];
    let mut fight = Fight::new(field(8, 1, vec![]), units, &[1, 100, 2]);
    let events = fight.shoot(1, 2);
    let end = Event::BattleEnded {
        winner: Some(TeamId::Soldiers),
        reason: EndReason::Eliminated,
        turn: 1,
    };
    let killed = Event::UnitKilled { unit: 2, by: 1 };
    assert!(events.ends_with(&[killed, end]));
}

#[test]
fn nobody_wins_when_the_last_of_both_teams_die_together() {
    let mut units = vec![soldier(1, at(0, 0)), alien(2, at(2, 0))];
    for unit in &mut units {
        unit.hp = 3;
    }
    let mut fight = Fight::new(field(8, 1, vec![]), units, &[]);
    let events = fight.throw(1, at(1, 0));
    let end = Event::BattleEnded {
        winner: None,
        reason: EndReason::Eliminated,
        turn: 1,
    };
    assert_eq!(events.last(), Some(&end));
}

#[test]
fn a_move_takes_one_action_and_at_most_the_speed_of_the_unit() {
    let units = vec![soldier(1, at(0, 0)), alien(2, at(9, 1))];
    let fence = wall(1, edge(1, 0, WEST_EDGE), LOW);
    let mut fight = Fight::new(field(10, 2, vec![fence]), units, &[]);
    let row = |steps| (1..=steps).map(|x| at(x, 0)).collect();
    let mut walk = |path| fight.refusal(Order::Move { unit: 1, path });
    // Over the fence it is 3, and 2 for every other step.
    assert_eq!(walk(row(6)), "That path costs 13, but the limit is 12.");
    assert_eq!(walk(vec![]), "A move needs at least one step.");
    assert_eq!(
        walk(vec![at(1, 0), at(3, 0)]),
        "There is no way from (1, 0, 0) to (3, 0, 0)."
    );
    let back = walk(vec![at(1, 0), at(0, 0)]);
    assert_eq!(back, "Somebody is standing at (0, 0, 0).");
    let next_to_the_alien = vec![at(1, 0), at(9, 1)];
    assert_eq!(
        walk(next_to_the_alien),
        "There is no way from (1, 0, 0) to (9, 1, 0)."
    );
    fight.walk(1, &row(5));
    assert_eq!(fight.position(1), Some(at(5, 0)));
    assert_eq!(fight.0.unit(1).map(Unit::actions), Some(1));
}

#[test]
fn an_unseen_unit_stops_a_move_and_the_dead_do_not() {
    // The soldier sees only the tiles right beside it, and it looks before it takes the next step.
    let mut blind = soldier(1, at(0, 0));
    blind.sight = 0;
    let mut hidden = alien(2, at(2, 0));
    hidden.hp = 1;
    let units = vec![blind, hidden, alien(3, at(7, 0))];
    let mut fight = Fight::new(field(8, 1, vec![]), units.clone(), &[]);
    fight.walk(1, &[at(1, 0), at(2, 0), at(3, 0)]);
    assert_eq!(fight.position(1), Some(at(1, 0)));

    let mut other = Fight::new(
        field(8, 1, vec![]),
        {
            let mut seeing = units;
            for unit in &mut seeing {
                unit.sight = 10;
            }
            seeing
        },
        &[1, 100, 2],
    );
    other.shoot(1, 2);
    other.end_turn();
    other.end_turn();
    other.walk(1, &[at(1, 0), at(2, 0), at(3, 0)]);
    assert_eq!(other.position(1), Some(at(3, 0)));
}

#[test]
fn a_reload_fills_the_clip_for_one_action() {
    let units = vec![soldier(1, at(0, 0)), alien(2, at(7, 0))];
    let mut fight = Fight::new(field(8, 1, vec![]), units, &[100]);
    let reload = || Order::Reload { unit: 1 };
    assert_eq!(fight.refusal(reload()), "Unit 1 is already loaded.");
    fight.shoot(1, 2);
    fight.end_turn();
    fight.end_turn();
    let events = fight.give(reload());
    assert_eq!(events.last(), Some(&Event::Reloaded { unit: 1 }));
    let state = fight.0.unit(1).map(|unit| (unit.actions(), unit.ammo()));
    assert_eq!(state, Some((1, 4)));
}

#[test]
fn refused_orders_use_up_no_luck() {
    let units = vec![soldier(1, at(0, 0)), alien(2, at(7, 0))];
    let same = || Battle::new(setup(field(8, 1, vec![]), units.clone()));
    let shoot = || Order::Shoot { unit: 1, target: 2 };
    let (Ok(mut patient), Ok(mut hasty)) = (same(), same()) else {
        unreachable!("The setup is fine.");
    };
    for _ in 0..5 {
        assert_eq!(hasty.submit(Order::Reload { unit: 1 }, "").ok(), None);
    }
    let (first, second) = (patient.submit(shoot(), ""), hasty.submit(shoot(), ""));
    assert_eq!(first, second);
}
