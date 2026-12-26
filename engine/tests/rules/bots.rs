//! What a bot has to do, whatever else it chooses.
//!
//! How it chooses is no rule and can change at any time, so nothing here pins it down. That a bot uses
//! only what its team knows is tested in `secrets.rs`. It cannot remember anything, because it is a
//! function that gets only a `TeamView`.

use std::slice;

use xpired_engine::battle::Battle;
use xpired_engine::battle::battlefield::unit::Unit;
use xpired_engine::bots::{CAREFUL, HUNTER, Temper, next_order, play};
use xpired_engine::events::{BattleSetup, Event, Order, TeamId, UnitSetup};
use xpired_engine::map_data::{Edge, HIGH, NORTH_EDGE, ObstacleData, Position, WEST_EDGE};
use xpired_engine::scenario::new_battle;
use xpired_engine::seed::Seed;

use crate::helpers::{
    Fight, alien, at, door, edge, field, frag, hut, setup, soldier, upstairs, wall,
};

const TEMPERS: [Temper; 2] = [CAREFUL, HUNTER];

/// Ask a bot for an order, and check that the rules allow it.
fn ask(battle: &Battle, temper: Temper) -> Order {
    let (order, why) = next_order(&battle.view(battle.team_moving()), &temper);
    assert_eq!(battle.check(&order), Ok(()), "{why}: {order:?}");
    order
}

fn unarmed(mut unit: UnitSetup) -> UnitSetup {
    unit.grenades.clear();
    unit
}

/// Give a unit a weapon that needs both actions of a turn, so it can move or fire and not both.
fn sniper(mut unit: UnitSetup) -> UnitSetup {
    unit.weapon.actions = 2;
    unarmed(unit)
}

/// Close off the east of a map that is 3 tiles high, between the columns 3 and 4, with a door in
/// the middle.
fn front(swings_into: Position) -> Vec<ObstacleData> {
    let mut way_through = door(1, edge(4, 1, WEST_EDGE), false);
    way_through.swings_into = Some(swings_into);
    vec![
        wall(2, edge(4, 0, WEST_EDGE), HIGH),
        way_through,
        wall(3, edge(4, 2, WEST_EDGE), HIGH),
    ]
}

#[test]
fn a_bot_knows_what_to_do_in_odd_situations() {
    let mut useless = unarmed(soldier(1, at(0, 1)));
    useless.weapon.clip = 0;
    let mut short = soldier(1, at(0, 1));
    if let Some(grenade) = short.grenades.first_mut() {
        grenade.reach = 3;
    }
    let mut weak = alien(9, at(6, 1));
    weak.hp = 1;
    // Walls so high that no grenade gets over them. In `hidden`, a friend sees the alien behind
    // them.
    let tower = (1..).zip(0..3);
    let tower = tower.map(|(id, y)| wall(id, edge(4, y, WEST_EDGE), 40));
    let hidden = vec![
        soldier(1, at(0, 1)),
        sniper(soldier(2, at(9, 1))),
        weak.clone(),
    ];
    let mut heavy = sniper(soldier(1, at(0, 1)));
    heavy.weapon.actions = 3;
    let across = wall(1, edge(1, 0, WEST_EDGE), HIGH);
    for (what, map, units) in [
        (
            "A weapon that never holds anything",
            field(12, 3, vec![]),
            vec![useless, weak.clone()],
        ),
        (
            "A weapon nobody can ever fire",
            field(12, 3, vec![]),
            vec![heavy, weak.clone()],
        ),
        (
            "A grenade that does not fly far",
            field(12, 3, vec![]),
            vec![short, weak],
        ),
        (
            "No way for a grenade",
            field(12, 3, tower.collect()),
            hidden,
        ),
        (
            "No way to the enemy",
            field(3, 1, vec![across]),
            vec![soldier(1, at(0, 0)), alien(9, at(2, 0))],
        ),
    ] {
        for temper in TEMPERS {
            let Ok((mut battle, _)) = Battle::new(setup(map.clone(), units.clone())) else {
                unreachable!("The setup is fine: {what}");
            };
            // Nobody has more than a few orders for one turn. After 10, a bot must be going around
            // in circles.
            let mut left = 10;
            while !battle.is_over() && battle.team_moving() == TeamId::Soldiers {
                left -= 1;
                assert!(left > 0, "{what}");
                let order = ask(&battle, temper);
                assert!(battle.submit(order).is_ok(), "{what}");
            }
        }
    }
}

/// Let a bot command the soldiers until they win. The only alien gets these orders and then waits.
fn hunt(what: &str, setup: &BattleSetup, orders: &[Order]) {
    for temper in TEMPERS {
        let Ok((mut battle, _)) = Battle::new(BattleSetup {
            max_turns: 40,
            ..setup.clone()
        }) else {
            unreachable!("The setup is fine: {what}");
        };
        let mut waiting = orders.iter();
        while !battle.is_over() {
            let order = if battle.team_moving() == TeamId::Soldiers {
                ask(&battle, temper)
            } else {
                waiting.next().cloned().unwrap_or(Order::EndTurn {})
            };
            assert!(battle.submit(order).is_ok(), "{what}");
        }
        let left = battle.units().into_iter().map(Unit::id);
        assert!(!left.collect::<Vec<_>>().contains(&9), "{what}, {temper:?}");
    }
}

#[test]
fn a_bot_finds_and_defeats_whoever_only_waits() {
    let weak = |tile| {
        let mut unit = unarmed(alien(9, tile));
        unit.hp = 1;
        unit
    };
    let open = || field(30, 3, vec![]);

    let squad = vec![
        soldier(1, at(1, 9)),
        soldier(2, at(3, 9)),
        weak(upstairs(5, 4, 1)),
    ];
    hunt("On a roof", &setup(hut(12), squad), &[]);

    // Walls all around the roof, so that nobody sees who is there before they are up there too.
    let mut castle = hut(12);
    let sides = [4, 5].into_iter().flat_map(|along| {
        [
            edge(4, along, WEST_EDGE),
            edge(6, along, WEST_EDGE),
            edge(along, 4, NORTH_EDGE),
            edge(along, 6, NORTH_EDGE),
        ]
    });
    let walls = (10..).zip(sides);
    castle
        .obstacles
        .extend(walls.map(|(id, side)| wall(id, Edge { level: 1, ..side }, HIGH)));
    let squad = vec![
        soldier(1, at(1, 9)),
        soldier(2, at(3, 9)),
        weak(upstairs(5, 4, 1)),
    ];
    hunt("On a roof with high walls", &setup(castle, squad), &[]);

    // Nobody can see into this room before its door is open.
    let room = vec![
        wall(2, edge(9, 4, WEST_EDGE), HIGH),
        wall(3, edge(10, 4, WEST_EDGE), HIGH),
        wall(4, edge(9, 4, NORTH_EDGE), HIGH),
        door(1, edge(9, 5, NORTH_EDGE), false),
    ];
    let squad = vec![soldier(1, at(1, 18)), soldier(2, at(3, 18)), weak(at(9, 4))];
    hunt("In a closed room", &setup(field(20, 20, room), squad), &[]);

    let behind = vec![soldier(1, at(3, 1)), weak(at(11, 0))];
    hunt(
        "Behind a door",
        &setup(field(12, 3, front(at(4, 1))), behind),
        &[],
    );

    // The bot finds out that somebody holds the door, but not that they leave.
    let held = vec![soldier(1, at(3, 1)), weak(at(4, 1))];
    let leave = Order::Move {
        unit: 9,
        path: [5, 6, 7, 8].map(|x| at(x, 0)).to_vec(),
    };
    for actions in [1, 2, 3] {
        let mut start = setup(field(12, 3, front(at(4, 1))), held.clone());
        start.rules.actions_per_turn = actions;
        hunt(
            "Not behind the door any more",
            &start,
            slice::from_ref(&leave),
        );
    }

    let pair = vec![
        sniper(soldier(1, at(1, 0))),
        sniper(soldier(2, at(1, 2))),
        weak(at(28, 1)),
    ];
    hunt(
        "Two snipers without anybody to cover",
        &setup(open(), pair),
        &[],
    );

    // Too far for a good shot, and nobody shoots back, so that nothing makes the sniper move.
    let mut poor = sniper(soldier(1, at(1, 1)));
    poor.aim = 20;
    let mut blind = weak(at(10, 1));
    blind.sight = 1;
    hunt(
        "A sniper with a poor shot",
        &setup(open(), vec![poor, blind]),
        &[],
    );
}

#[test]
fn two_bots_do_not_wait_for_each_other() {
    for unit in [|unit| unit, sniper] {
        let at_a_door = |swings_into| {
            let units = vec![unit(soldier(1, at(3, 1))), unit(alien(9, at(4, 1)))];
            setup(field(12, 3, front(swings_into)), units)
        };
        let on_two_floors = |below: TeamId| {
            let (mut one, mut other) = (soldier(1, at(4, 4)), alien(9, upstairs(5, 5, 1)));
            if below == TeamId::Aliens {
                (one.position, other.position) = (other.position, one.position);
            }
            setup(hut(12), vec![unit(one), unit(other)])
        };
        for (what, start) in [
            ("A door to the west", at_a_door(at(3, 1))),
            ("A door to the east", at_a_door(at(4, 1))),
            ("The alien on the roof", on_two_floors(TeamId::Soldiers)),
            ("The soldier on the roof", on_two_floors(TeamId::Aliens)),
        ] {
            for seed in 0..5 {
                let seed = Seed::from(seed);
                let long = BattleSetup {
                    max_turns: 40,
                    seed,
                    ..start.clone()
                };
                let Ok((mut battle, _)) = Battle::new(long) else {
                    unreachable!("The setup is fine: {what}");
                };
                assert!(play(&mut battle).is_ok(), "{what}");
                assert_eq!(battle.units().len(), 1, "{what}, seed {seed:?}");
            }
        }
    }
}

#[test]
fn in_whole_battles_bots_get_what_they_expect_and_somebody_wins() {
    let (mut shots, mut blasts) = (0, 0);
    for seed in 0..12 {
        let Ok(start) = new_battle(Seed::from(seed)) else {
            unreachable!("There is a battle for every seed.");
        };
        let Ok((mut battle, _)) = Battle::new(start) else {
            unreachable!("The setup is fine.");
        };
        while !battle.is_over() {
            let team = battle.team_moving();
            let temper = if team == TeamId::Aliens {
                HUNTER
            } else {
                CAREFUL
            };
            let (order, why) = next_order(&battle.view(team), &temper);
            let offered = battle.choices();
            let Ok(outcome) = battle.submit(order.clone()) else {
                unreachable!("A bot gives only orders that are allowed: {order:?}");
            };
            for event in &outcome.events {
                match (&order, event) {
                    (
                        Order::Shoot { unit, target },
                        Event::ShotFired {
                            chance: Some(chance),
                            cover: Some(cover),
                            flanked: Some(flanked),
                            ..
                        },
                    ) => {
                        assert_eq!(why, format!("Best shot available, {chance}%"));
                        let mut choices = offered.iter().filter(|each| each.unit == *unit);
                        let choice = choices.next().map(|each| &each.shots);
                        let shot =
                            choice.and_then(|all| all.iter().find(|each| each.target == *target));
                        let shown = shot.map(|each| (each.chance, each.cover, each.flanked));
                        assert_eq!(shown, Some((*chance, *cover, *flanked)));
                        shots += 1;
                    }
                    (Order::ThrowGrenade { .. }, Event::UnitDamaged { unit, .. }) => {
                        assert_ne!(battle.team_of(*unit), Some(team), "Seed {seed}, {order:?}");
                        blasts += 1;
                    }
                    _ => {}
                }
            }
        }
        assert!(battle.teams().iter().any(|&team| {
            battle
                .units()
                .iter()
                .any(|unit| battle.team_of(unit.id()) == Some(team))
        }));
        assert!(
            // When time runs out, the turn number goes one above the limit.
            battle.turn() <= battle.setup().max_turns,
            "Nobody won with seed {seed}"
        );
    }
    assert!(shots > 100 && blasts > 10, "{shots} shots, {blasts} hurt");
}

#[test]
fn a_bot_hurts_nobody_of_its_own_squad_with_a_grenade() {
    let throws = |friend: Position, blast: u32, obstacles: Vec<ObstacleData>| {
        let mut thrower = soldier(1, at(1, 3));
        let mut grenade = frag();
        grenade.blast = blast;
        thrower.grenades = vec![grenade];
        let mut target = alien(9, at(6, 3));
        target.hp = 1;
        let units = vec![thrower, unarmed(soldier(2, friend)), target];
        let mut fight = Fight::new(field(12, 7, obstacles), units, &[]);
        // The friend has nothing left to do, so that the bot can only command the thrower.
        fight.give(Order::Overwatch { unit: 2 });
        TEMPERS.map(|temper| matches!(ask(&fight.0, temper), Order::ThrowGrenade { .. }))
    };
    let between = |hp| {
        let mut wall = wall(1, edge(7, 3, WEST_EDGE), HIGH);
        wall.hp = hp;
        vec![wall]
    };
    // The blast goes 2 tiles far, and the friend is 3 tiles away. Then 2.
    assert_eq!(throws(at(6, 6), 4, vec![]), [true; 2]);
    assert_eq!(throws(at(6, 5), 4, vec![]), [false; 2]);
    // The grenade that somebody has counts, and not the usual one. This blast goes 3 tiles far.
    assert_eq!(throws(at(6, 6), 9, vec![]), [false; 2]);
    // This one goes 5 tiles far, which is where the thrower stands.
    assert_eq!(throws(at(11, 6), 25, vec![]), [false; 2]);
    // A wall protects the friend only if it would still stand after the 8 damage of the explosion.
    assert_eq!(throws(at(7, 3), 4, between(9)), [true; 2]);
    assert_eq!(throws(at(7, 3), 4, between(8)), [false; 2]);
}

/// Let a soldier throw a grenade at a tile, and leave the next turn to an alien near the hut.
fn beside_the_hut(unit: UnitSetup, target: Position) -> Fight {
    let units = vec![soldier(1, at(0, 4)), unarmed(unit)];
    let mut fight = Fight::new(hut(12), units, &[]);
    fight.throw(1, target);
    fight.end_turn();
    fight
}

/// A grenade here makes the hut fall at the end of the aliens' turn.
const AT_THE_HUT: Position = at(3, 4);

#[test]
fn a_bot_gets_out_of_a_building_that_is_about_to_fall() {
    // From the roof, the ladder is one step or two away, and costs 4.
    for (inside, speed) in [
        (at(5, 5), 2),
        (at(5, 5), 12),
        (upstairs(4, 5, 1), 4),
        (upstairs(5, 5, 1), 4),
        (upstairs(5, 5, 1), 12),
    ] {
        for temper in TEMPERS {
            let mut unit = alien(9, inside);
            unit.speed = speed;
            let mut fight = beside_the_hut(unit, AT_THE_HUT);
            let is_inside = |fight: &Fight| {
                let place = fight.position(9);
                place.is_some_and(|tile| fight.0.unsafe_tiles().contains(&tile))
            };
            assert!(is_inside(&fight));
            while is_inside(&fight) {
                let order = ask(&fight.0, temper);
                // Nothing else is worth an action before it is outside.
                let is_leaving = matches!(order, Order::Move { .. });
                assert!(is_leaving, "{inside:?}, {temper:?}: {order:?}");
                fight.give(order);
            }
        }
    }
}

#[test]
fn a_bot_without_the_time_to_get_out_does_something_else() {
    // The ladder costs 4, and with a speed of 2 no move may cost more than 2. So there is no way
    // down.
    for inside in [upstairs(4, 5, 1), upstairs(5, 5, 1)] {
        let mut unit = alien(9, inside);
        unit.speed = 2;
        let fight = beside_the_hut(unit, AT_THE_HUT);
        for temper in TEMPERS {
            let order = ask(&fight.0, temper);
            // Walking a part of the way would only waste the turn, and so would giving up. There is
            // an enemy in view, so it can still fight.
            let is_wasted = matches!(order, Order::Move { .. } | Order::EndTurn {});
            assert!(!is_wasted, "{inside:?}, {temper:?}: {order:?}");
        }
    }
}

#[test]
fn a_bot_stays_out_of_a_building_that_is_about_to_fall() {
    let goes_in = |start: Position, target: Position, temper: Temper| {
        let mut unit = alien(9, start);
        unit.sight = 3;
        let fight = beside_the_hut(unit, target);
        let Order::Move { path, .. } = ask(&fight.0, temper) else {
            return false;
        };
        path.iter()
            .any(|tile| matches!((tile.x, tile.y), (4 | 5, 4 | 5)))
    };
    let mut tempted = 0;
    // A bot that never wants to go there would pass this test too. So it also counts how often one
    // goes in when the grenade falls far away, and the hut is safe.
    for start in (3..=6).flat_map(|x| [at(x, 1), at(x, 9)]) {
        for temper in TEMPERS {
            tempted += i32::from(goes_in(start, at(0, 9), temper));
            assert!(!goes_in(start, AT_THE_HUT, temper), "{start:?}, {temper:?}");
        }
    }
    assert!(tempted > 0, "Nobody would have gone in anyway.");
}
