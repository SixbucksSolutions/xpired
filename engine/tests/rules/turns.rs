use xpired_engine::battle::battlefield::unit::Unit;
use xpired_engine::events::{EndReason, Event, Order, TeamId, UnitSetup};
use xpired_engine::map_data::{Position, WEST_EDGE};

use crate::helpers::{Fight, alien, at, door, edge, field, setup, soldier, without_tiles};

const fn moved(unit: u32, to: Position) -> Event {
    Event::UnitMoved { unit, to }
}

fn row(columns: &[i32]) -> Vec<Position> {
    columns.iter().map(|&x| at(x, 0)).collect()
}

fn blind(mut unit: UnitSetup) -> UnitSetup {
    unit.sight = 0;
    unit
}

fn tough(mut unit: UnitSetup) -> UnitSetup {
    unit.hp = 99;
    unit
}

const fn is_end(event: &Event) -> bool {
    matches!(event, Event::BattleEnded { .. })
}

fn actions(fight: &Fight) -> Option<u32> {
    fight.0.unit(1).map(Unit::actions)
}

#[test]
fn both_teams_take_turns_until_time_runs_out() {
    let units = vec![alien(1, at(3, 0)), soldier(2, at(0, 0))];
    let mut short = setup(field(4, 1, vec![]), units);
    short.max_turns = 2;
    let mut fight = Fight::from_setup(short, &[]);
    for _ in 0..4 {
        fight.end_turn();
    }
    let mut turns = fight.events();
    turns.retain(|event| matches!(event, Event::TurnStarted { .. } | Event::BattleEnded { .. }));
    let started = |turn, team| Event::TurnStarted { turn, team };
    let expected = [
        started(1, TeamId::Soldiers),
        started(1, TeamId::Aliens),
        started(2, TeamId::Soldiers),
        started(2, TeamId::Aliens),
        Event::BattleEnded {
            winner: None,
            reason: EndReason::TurnLimit,
            turn: 2,
        },
    ];
    assert_eq!(turns, expected);
    assert!(fight.0.is_over());
    assert_eq!(fight.refusal(Order::EndTurn {}), "The battle is over.");
    assert_eq!(fight.0.choices(), []);
}

#[test]
fn the_team_with_somebody_left_wins() {
    // The soldier throws at the alien, and then, in another battle, at their own feet. So a team can
    // also win in the turn of the other one.
    for (target, dead, winner) in [
        (at(6, 0), 2, TeamId::Soldiers),
        (at(0, 0), 1, TeamId::Aliens),
    ] {
        let mut units = vec![soldier(1, at(0, 0)), alien(2, at(6, 0))];
        for unit in &mut units {
            unit.hp = 3;
        }
        let mut fight = Fight::new(field(8, 1, vec![]), units, &[]);
        let events = fight.throw(1, target);
        let end = Event::BattleEnded {
            winner: Some(winner),
            reason: EndReason::Eliminated,
            turn: 1,
        };
        let killed = Event::UnitKilled { unit: dead, by: 1 };
        assert!(events.ends_with(&[killed, end]));
    }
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
    // Nobody is said to have won after the first of the two deaths either.
    let ends = events.iter().filter(|event| is_end(event));
    assert_eq!(ends.collect::<Vec<_>>(), [&end]);
    assert_eq!(events.last(), Some(&end));
}

#[test]
fn moves_reloads_and_doors_cost_one_action_and_everything_else_costs_all() {
    let way_out = door(1, edge(1, 0, WEST_EDGE), false);
    let units = vec![soldier(1, at(1, 0)), tough(alien(2, at(7, 0)))];
    // Both shots are misses.
    let mut fight = Fight::new(field(8, 1, vec![way_out]), units, &[100, 100]);
    let walk = |x| Order::Move {
        unit: 1,
        path: row(&[x]),
    };
    let use_door = || Order::UseDoor { unit: 1, door: 1 };
    let shoot = || Order::Shoot { unit: 1, target: 2 };
    let throw = Order::ThrowGrenade {
        unit: 1,
        at: at(4, 0),
    };
    let reload = || Order::Reload { unit: 1 };
    assert_eq!(fight.refusal(reload()), "Unit 1 is already loaded.");
    // One line for each turn: the orders, each with how many actions are left after it.
    let turns = [
        vec![(shoot(), 0)],
        vec![(shoot(), 0)],
        vec![(reload(), 1), (walk(2), 0)],
        vec![(walk(1), 1), (use_door(), 0)],
        vec![(throw, 0)],
        vec![(use_door(), 1), (walk(2), 0)],
        vec![(Order::Overwatch { unit: 1 }, 0)],
    ];
    for orders in turns {
        for (order, left) in orders {
            fight.give(order);
            assert_eq!(actions(&fight), Some(left));
        }
        assert_eq!(fight.refusal(walk(0)), "Unit 1 has no actions left.");
        fight.end_turn();
        let theirs = |fight: &Fight| fight.0.unit(2).map(Unit::actions);
        assert_eq!(theirs(&fight), Some(2));
        let nobodys = fight.refusal(walk(0));
        assert_eq!(nobodys, "Unit 1 cannot take orders now.");
        fight.end_turn();
        assert_eq!((actions(&fight), theirs(&fight)), (Some(2), Some(0)));
    }
    // The clip is full again after the reload, although two shots were gone.
    assert_eq!(fight.0.unit(1).map(Unit::ammo), Some(4));
}

#[test]
fn a_reload_fills_the_weapon_from_empty_and_from_half_full() {
    // The clip of a rifle holds 4.
    for fired in [4, 2] {
        let units = vec![soldier(1, at(0, 0)), alien(2, at(7, 0))];
        let mut fight = Fight::new(field(8, 1, vec![]), units, &vec![100; fired]);
        let ammo = |fight: &Fight| fight.0.unit(1).map(Unit::ammo);
        for left in (0..4).rev().take(fired) {
            fight.shoot(1, 2);
            assert_eq!(ammo(&fight), Some(left));
            fight.end_turn();
            fight.end_turn();
        }
        fight.give(Order::Reload { unit: 1 });
        assert_eq!(ammo(&fight), Some(4), "After {fired} shots");
    }
}

#[test]
fn a_weapon_can_need_more_actions_than_are_left() {
    let mut slow = soldier(1, at(0, 0));
    slow.weapon.actions = 2;
    let units = vec![slow, alien(2, at(7, 0))];
    let mut fight = Fight::new(field(8, 1, vec![]), units, &[100]);
    fight.walk(1, &row(&[1]));
    for order in [
        Order::Shoot { unit: 1, target: 2 },
        Order::Overwatch { unit: 1 },
    ] {
        assert_eq!(fight.refusal(order), "Unit 1 needs 2 actions to fire.");
    }
    fight.end_turn();
    fight.end_turn();
    fight.shoot(1, 2);
}

#[test]
fn a_path_has_to_be_open_free_and_short_enough() {
    // S is the soldier who walks, F a friend and A an alien in view:
    //
    //   . S . . .
    //   . F . . .
    //   . . . A .
    let crossroads = || {
        let units = vec![
            soldier(1, at(1, 0)),
            soldier(3, at(1, 1)),
            alien(2, at(3, 2)),
        ];
        Fight::new(field(9, 4, vec![]), units, &[])
    };
    let refused = [
        (vec![], "A move needs at least one step."),
        (
            row(&[2, 3, 4, 5, 6, 7, 8]),
            "That path costs 14, but the limit is 12.",
        ),
        (row(&[2, 4]), "There is no way from (2, 0, 0) to (4, 0, 0)."),
        (row(&[1]), "There is no way from (1, 0, 0) to (1, 0, 0)."),
        // Nobody comes back to where they started, not even on the way to somewhere else.
        (row(&[2, 1]), "Somebody is standing at (1, 0, 0)."),
        (row(&[2, 1, 0]), "Somebody is standing at (1, 0, 0)."),
        (
            vec![at(1, 1), at(1, 2)],
            "Somebody is standing at (1, 1, 0).",
        ),
        (
            vec![at(2, 1), at(3, 2), at(4, 3)],
            "Somebody is standing at (3, 2, 0).",
        ),
    ];
    for (path, why) in refused {
        assert_eq!(crossroads().refusal(Order::Move { unit: 1, path }), why);
    }
    // All of the speed can be used up, and any other tile can be crossed twice. The diagonal step
    // leads past the friend.
    for path in [
        row(&[2, 3, 4, 5, 6, 7]),
        row(&[2, 3, 2, 3, 2, 3]),
        vec![at(2, 1)],
    ] {
        let mut fight = crossroads();
        fight.walk(1, &path);
        assert_eq!(fight.position(1), path.last().copied());
    }
}

#[test]
fn somebody_unseen_ends_a_move_and_nobody_is_told_why() {
    let units = vec![blind(soldier(1, at(0, 0))), blind(alien(2, at(2, 0)))];
    let mut fight = Fight::new(field(8, 1, vec![]), units, &[]);
    let order = |path| Order::Move { unit: 1, path };
    let given = |path| Event::OrderGiven {
        team: TeamId::Soldiers,
        order: order(path),
    };
    let events = fight.give(order(row(&[1, 2, 3])));
    let expected = [given(row(&[1, 2, 3])), moved(1, at(1, 0))];
    assert_eq!(without_tiles(&events), expected);
    assert_eq!(actions(&fight), Some(1));
    // When not even the first step is possible, the action is gone all the same.
    assert_eq!(fight.give(order(row(&[2]))), [given(row(&[2]))]);
    assert_eq!(actions(&fight), Some(0));
    let told = fight.1.iter().skip(1);
    assert!(
        told.map(|each| each.learned_by(TeamId::Aliens))
            .all(<[_]>::is_empty)
    );
}

#[test]
fn an_enemy_who_is_only_remembered_makes_no_path_illegal() {
    let units = vec![blind(soldier(1, at(0, 0))), alien(2, at(3, 0))];
    let mut fight = Fight::new(field(8, 1, vec![]), units, &[100]);
    fight.end_turn();
    // The soldiers remember the alien on the tile where the shot came into view, right beside their own.
    // That does not keep anybody from walking there. The alien itself does.
    fight.shoot(2, 1);
    fight.end_turn();
    let known = fight.0.known(TeamId::Soldiers).last_known();
    assert_eq!(known.get(&2), Some(&at(1, 0)));
    fight.walk(1, &row(&[1, 2, 3, 4]));
    assert_eq!(fight.position(1), Some(at(2, 0)));
}

#[test]
fn the_dead_are_in_nobodys_way() {
    let mut weak = alien(2, at(2, 0));
    weak.hp = 2;
    let units = vec![soldier(1, at(0, 0)), weak, alien(3, at(7, 0))];
    let mut fight = Fight::new(field(8, 1, vec![]), units, &[1, 100, 2]);
    fight.shoot(1, 2);
    fight.end_turn();
    fight.end_turn();
    fight.walk(1, &row(&[1, 2, 3]));
    assert_eq!(fight.position(1), Some(at(3, 0)));
}

#[test]
fn whoever_spots_an_enemy_on_the_way_keeps_walking() {
    let mut walker = soldier(1, at(0, 0));
    walker.sight = 3;
    // The soldier sees 3 tiles far. After the first step the alien is 3 away, and after the second
    // a little more.
    let units = vec![walker, blind(alien(2, at(4, 0)))];
    let mut fight = Fight::new(field(8, 4, vec![]), units, &[]);
    let path = [at(1, 0), at(1, 1), at(1, 2), at(1, 3)];
    let events = fight.walk(1, &path);
    let team = TeamId::Soldiers;
    let expected = [
        moved(1, path[0]),
        Event::UnitSpotted { team, unit: 2 },
        moved(1, path[1]),
        Event::UnitLost { team, unit: 2 },
        moved(1, path[2]),
        moved(1, path[3]),
    ];
    assert_eq!(without_tiles(&events).get(1..), Some(expected.as_slice()));
}
