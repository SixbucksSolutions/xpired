use xpired_engine::battle::battlefield::unit::Unit;
use xpired_engine::events::{Event, Order, ShotResult, TeamId, UnitSetup};
use xpired_engine::map_data::{
    ANYTHING, EXPLOSIONS, HIGH, LOW, LOW_COVER, MapData, NORTH_EDGE, ObstacleData, POOR_COVER,
    Position, UNBREAKABLE, WEST_EDGE,
};
use xpired_engine::shots::{Shooter, shot_odds};

use crate::helpers::{
    Fight, Shot, a_crate, alien, at, door, edge, field, floor, grid, pane, raise, shots, soldier,
    upstairs, wall,
};

/// Let a soldier fire from one tile at an alien on another. The roll of 100 makes it a miss, so
/// nobody has to say what else to roll.
fn shot_between(map: &MapData, start: Position, target: Position) -> Shot {
    let units = vec![soldier(1, start), alien(2, target)];
    let mut fight = Fight::new(map.clone(), units, &[100]);
    let events = fight.shoot(1, 2);
    let [shot] = shots(&events)[..] else {
        unreachable!("There is one shot.");
    };
    shot
}

fn chance_at(target: Position, change: impl Fn(&mut UnitSetup)) -> i32 {
    let mut shooter = soldier(1, at(1, 1));
    change(&mut shooter);
    let map = field(12, 6, vec![]);
    let mut fight = Fight::new(map, vec![shooter, alien(2, target)], &[100]);
    let fired = shots(&fight.shoot(1, 2));
    fired.first().map_or(0, |shot| shot.chance)
}

#[test]
fn a_weapon_gains_and_loses_with_the_distance() {
    // The shooter stands at (1, 1), so column 6 is 5 tiles away. There, distance changes nothing. A
    // rifle gets 6 for every tile that the target is closer.
    assert_eq!(chance_at(at(6, 1), |_| ()), 70);
    assert_eq!(chance_at(at(10, 1), |_| ()), 70);
    assert_eq!(chance_at(at(4, 1), |_| ()), 82);
    assert_eq!(chance_at(at(9, 1), |unit| unit.weapon.far = 10), 40);
    assert_eq!(chance_at(at(6, 1), |unit| unit.weapon.aim = -15), 55);
    // Distances are rounded down: from 4.2 to 4, and from 5.7 to 5.
    assert_eq!(chance_at(at(4, 4), |_| ()), 76);
    assert_eq!(chance_at(at(5, 5), |unit| unit.weapon.far = 10), 70);
}

#[test]
fn a_chance_stays_within_its_limits() {
    for (aim, chance) in [(95, 95), (96, 95), (5, 5), (4, 5)] {
        assert_eq!(chance_at(at(6, 1), |unit| unit.aim = aim), chance);
    }
}

#[test]
fn only_a_storey_of_height_gives_the_bonus() {
    for (height, chance) in [(7, 70), (8, 90), (-8, 70)] {
        // The shooter stands on a hill, or in a pit when the height is negative. The hill ends
        // right beside the shooter and the pit right beside the target, because its wall would
        // block the line anywhere else.
        let rim = if height > 0 { 2 } else { 8 };
        let map = raise(
            field(12, 3, vec![]),
            |tile| if tile.x < rim { height } else { 0 },
        );
        assert_eq!(shot_between(&map, at(1, 1), at(8, 1)).chance, chance);
    }
    // Being high up is no help when the target is as high.
    let plateau = raise(field(12, 3, vec![]), |_| 8);
    assert_eq!(shot_between(&plateau, at(1, 1), at(8, 1)).chance, 70);
    // The number of a level says nothing about its height. This roof is on level 1 and only 7 high.
    let mut low_roof = field(12, 3, vec![]);
    low_roof.tiles.push(floor(upstairs(1, 1, 1), 7));
    let roof = upstairs(1, 1, 1);
    assert_eq!(shot_between(&low_roof, roof, at(8, 1)).chance, 70);
}

#[test]
fn a_roll_right_at_a_limit_counts_as_the_better_result() {
    // Behind the fence, which gives 20, the chance is 50. So a roll up to 50 hits, the fence stops
    // the shot from 51 to 70, and 71 is a miss. Of the hits, a second roll up to 10 is critical. An
    // aim of -500 gives the lowest chance, which is 5, and the fence comes on top of that: it stops
    // 6 to 25.
    let cases = [
        (70, vec![50, 61, 3], ShotResult::Hit),
        (70, vec![50, 11, 3], ShotResult::Hit),
        (70, vec![50, 10, 3], ShotResult::Critical),
        (70, vec![51], ShotResult::Cover),
        (70, vec![70], ShotResult::Cover),
        (70, vec![71], ShotResult::Miss),
        (-500, vec![5, 11, 3], ShotResult::Hit),
        (-500, vec![25], ShotResult::Cover),
        (-500, vec![26], ShotResult::Miss),
    ];
    for (aim, rolls, result) in cases {
        let map = field(12, 3, vec![wall(1, edge(8, 1, WEST_EDGE), LOW)]);
        let mut shooter = soldier(1, at(1, 1));
        shooter.aim = aim;
        let mut fight = Fight::new(map, vec![shooter, alien(2, at(8, 1))], &rolls);
        let events = fight.shoot(1, 2);
        let expected = Shot {
            unit: 1,
            target: 2,
            line: (at(1, 1), at(8, 1)),
            chance: if aim > 0 { 50 } else { 5 },
            cover: 20,
            roll: rolls[0],
            result,
        };
        assert_eq!(shots(&events), [expected], "{rolls:?}");
        let hp = match result {
            ShotResult::Hit => 2,
            ShotResult::Critical => 0,
            ShotResult::Cover | ShotResult::Miss => 5,
        };
        assert_eq!(fight.hp(2), hp);
    }
}

#[test]
fn somebody_without_low_cover_is_flanked_and_easier_to_hit_badly() {
    // A critical hit has a chance of 10 percent, and 50 more against somebody who is flanked. It
    // does 3 + 2 damage here, which kills the alien.
    for (cover, roll, hp) in [
        (POOR_COVER, 60, 0),
        (POOR_COVER, 61, 2),
        (LOW_COVER - 1, 60, 0),
        (LOW_COVER, 11, 2),
    ] {
        let mut fence = wall(1, edge(8, 1, WEST_EDGE), LOW);
        fence.cover = cover;
        let units = vec![soldier(1, at(1, 1)), alien(2, at(8, 1))];
        let mut fight = Fight::new(field(12, 3, vec![fence]), units, &[1, roll, 3]);
        let events = fight.shoot(1, 2);
        assert_eq!(fight.hp(2), hp, "{cover} and a roll of {roll}");
        let is_marked = |event: &Event| {
            matches!(
                event,
                Event::ShotFired {
                    flanked: Some(true),
                    ..
                }
            )
        };
        assert_eq!(events.iter().any(is_marked), cover < LOW_COVER);
    }
}

#[test]
fn a_hit_rolls_for_a_critical_one_without_any_chance_and_then_for_its_damage() {
    let mut shooter = soldier(1, at(1, 1));
    // With the 50 for a target without cover, the chance is 0, so not even a roll of 1 is critical.
    shooter.weapon.critical = -50;
    // It rolls for its damage even if 2 is the only number possible.
    for (highest, damage) in [(4, 2), (4, 4), (2, 2)] {
        shooter.weapon.damage_high = highest;
        let units = vec![shooter.clone(), alien(2, at(8, 1))];
        // If it did not roll for a critical hit, the second 1 would be its damage. A rifle never
        // rolls that, and the dice would stop the test.
        let mut fight = Fight::new(field(12, 3, vec![]), units, &[1, 1, damage]);
        fight.shoot(1, 2);
        assert_eq!(fight.hp(2), 5 - damage);
    }
}

#[test]
fn cover_takes_damage_when_it_stops_a_shot_and_always_from_a_weapon_that_tears() {
    // The chance is 50: a miss, a hit, and a shot that the fence stops.
    for (rolls, is_stopped) in [
        (vec![100], false),
        (vec![1, 100, 2], false),
        (vec![60], true),
    ] {
        for tears in [false, true] {
            for toughness in [ANYTHING, EXPLOSIONS, UNBREAKABLE] {
                let mut fence = wall(1, edge(8, 1, WEST_EDGE), LOW);
                fence.toughness = toughness;
                let mut shooter = soldier(1, at(1, 1));
                shooter.weapon.tears = tears;
                shooter.weapon.cover_damage = 5;
                let units = vec![shooter, alien(2, at(8, 1))];
                let mut fight = Fight::new(field(12, 3, vec![fence]), units, &rolls);
                fight.shoot(1, 2);
                let is_hurt = toughness == ANYTHING && (tears || is_stopped);
                let left = if is_hurt { 1 } else { 6 };
                assert_eq!(fight.wall_hp(1), Some(left), "{rolls:?} {tears}");
            }
        }
    }
}

#[test]
fn the_ground_that_stops_a_shot_takes_no_damage_and_neither_does_a_wall_on_it() {
    // Seen from the target, the ground in the west is 4 higher, with a wall on its rim. Both give
    // 20, and the ground comes first. The chance is 62, so 80 is a shot that the cover stops.
    let map = field(12, 3, vec![wall(1, edge(8, 1, WEST_EDGE), 1)]);
    let map = raise(map, |tile| if tile.x < 8 { 4 } else { 0 });
    let units = vec![soldier(1, at(5, 1)), alien(2, at(8, 1))];
    let mut fight = Fight::new(map, units, &[80]);
    let events = fight.shoot(1, 2);
    let result = shots(&events).first().map(|shot| shot.result);
    assert_eq!(result, Some(ShotResult::Cover));
    assert_eq!(fight.wall_hp(1), Some(6));
}

/// Return the line that a shot takes, and how much cover the target has against it.
fn line_of(map: &MapData, start: Position, target: Position) -> ((Position, Position), i32) {
    let shot = shot_between(map, start, target);
    (shot.line, shot.cover)
}

#[test]
fn a_shooter_leans_out_to_leave_the_target_the_least_cover() {
    //       x=1  2 ... 8
    // y=2    n    .    _     The crate C hides the target T from the shooter S,
    // y=3    S  C .    T     who can lean into n or s.
    // y=4    s    .    .     _ is the low wall north of T.
    //
    // From n, which is farther north than T, that wall would protect the target. From s, nothing
    // does.
    let obstacles = vec![
        a_crate(1, at(2, 3), HIGH),
        wall(2, edge(8, 3, NORTH_EDGE), LOW),
    ];
    let map = field(12, 7, obstacles.clone());
    let (start, target) = (at(1, 3), at(8, 3));
    assert_eq!(line_of(&map, start, target), ((at(1, 4), target), 0));
    // With the wall south of the target, it is the other way around.
    let mut other = map;
    other.obstacles = vec![
        a_crate(1, at(2, 3), HIGH),
        wall(2, edge(8, 4, NORTH_EDGE), LOW),
    ];
    assert_eq!(line_of(&other, start, target), ((at(1, 2), target), 0));
}

#[test]
fn of_lines_that_are_equally_good_a_shot_takes_the_first() {
    let (west, east) = (at(2, 3), at(9, 3));
    let line = |obstacles: Vec<ObstacleData>, start, target| {
        line_of(&field(12, 7, obstacles), start, target).0
    };
    // The shooter could lean around this crate, and does not have to.
    let beside = vec![a_crate(1, at(2, 2), HIGH)];
    assert_eq!(line(beside, west, east), (west, east));
    // Around something in the east, somebody leans south first. The line stays the same when the
    // other one fires, because the order goes by the tiles and not by who shoots.
    let in_the_way = vec![a_crate(1, at(3, 3), HIGH)];
    assert_eq!(line(in_the_way.clone(), west, east), (at(2, 4), east));
    assert_eq!(line(in_the_way, east, west), (east, at(2, 4)));
    // Now a wall in the middle blocks the straight line. The one in the west has a crate behind
    // them, and around something in the west, somebody leans north first.
    let behind = |x| a_crate(1, at(x, 3), HIGH);
    let middle = wall(2, edge(6, 3, WEST_EDGE), HIGH);
    let other = vec![behind(1), middle.clone()];
    assert_eq!(line(other, west, east), (at(2, 2), east));
    // When both can lean, the one farther west does, whoever of the two fires.
    let mut far = behind(10);
    far.id = 3;
    let both = vec![behind(1), middle, far];
    assert_eq!(line(both.clone(), west, east), (at(2, 2), east));
    assert_eq!(line(both, east, west), (east, at(2, 2)));
}

#[test]
fn a_target_that_leans_out_has_the_cover_around_its_own_tile() {
    let map = field(12, 7, vec![wall(1, edge(8, 3, WEST_EDGE), HIGH)]);
    let (start, target) = (at(1, 3), at(8, 3));
    assert_eq!(line_of(&map, start, target), ((start, at(8, 2)), 40));
}

#[test]
fn distance_and_height_count_from_where_the_shooter_stands() {
    // Two walls leave the shooter at (5, 5) only one way to lean, which is north to (5, 4). That is
    // 4 tiles from the target and not 5, and a rifle would hit more often from there. On the hill,
    // it is also 2 lower than the shooter, and so not a whole storey above the target.
    let obstacles = vec![
        wall(1, edge(6, 5, WEST_EDGE), HIGH),
        wall(2, edge(5, 6, NORTH_EDGE), HIGH),
    ];
    let map = field(12, 7, obstacles);
    for (height, chance) in [(0, 70), (8, 90)] {
        let hill = raise(map.clone(), |tile| match (tile.x, tile.y) {
            (5, 5) => height,
            (5, 4) => (height - 2).max(0),
            _ => 0,
        });
        let shot = shot_between(&hill, at(5, 5), at(9, 2));
        assert_eq!((shot.line.0, shot.chance), (at(5, 4), chance));
    }
}

#[test]
fn everything_about_a_shot_happens_in_its_order() {
    // A high wall, 10 to 13, protects alien 2 and hides alien 3 behind it. The soldier fires
    // through the pane in column 4, and tears wall 13 down with the same shot. The aliens see only
    // 3 tiles far, and alien 2 leans out to the south. So they learn
    // that the shot came into their view from (5, 4).
    let screen = (0..4_i32).map(|y| wall(10 + y.unsigned_abs(), edge(8, y, WEST_EDGE), HIGH));
    let mut obstacles: Vec<_> = screen.collect();
    obstacles.push(pane(1, edge(4, 3, WEST_EDGE)));
    let mut shooter = soldier(1, at(1, 3));
    shooter.weapon.tears = true;
    shooter.weapon.cover_damage = 6;
    let mut units = vec![alien(2, at(8, 3)), alien(3, at(10, 3))];
    for unit in &mut units {
        unit.sight = 3;
        unit.hp = 3;
    }
    units.push(shooter);
    let mut fight = Fight::new(field(12, 5, obstacles), units, &[1, 100, 4]);
    let order = Order::Shoot { unit: 1, target: 2 };
    let events = fight.give(order.clone());
    assert!(matches!(events.get(1), Some(Event::ShotFired { .. })));
    let broken = |obstacle, amount| Event::ObstacleDamaged {
        obstacle,
        amount,
        hp: 0,
    };
    let expected = [
        Event::OrderGiven {
            team: TeamId::Soldiers,
            order,
        },
        Event::UnitRevealed {
            team: TeamId::Aliens,
            unit: 1,
            at: at(5, 4),
        },
        broken(1, 1),
        broken(13, 6),
        // The hole in the wall shows this one before anybody is hurt.
        Event::UnitSpotted {
            team: TeamId::Soldiers,
            unit: 3,
        },
        // All of the damage counts, although it is more than the alien had left.
        Event::UnitDamaged {
            unit: 2,
            amount: 4,
            hp: 0,
        },
        Event::UnitKilled { unit: 2, by: 1 },
    ];
    let is_other =
        |event: &&Event| matches!(event, Event::ShotFired { .. } | Event::SightChanged { .. });
    let rest = events.iter().filter(|event| !is_other(event));
    assert_eq!(rest.collect::<Vec<_>>(), expected.each_ref());
    // What only the dead alien saw goes out of view after all of that.
    let last = events.last();
    assert!(matches!(
        last,
        Some(Event::SightChanged {
            team: TeamId::Aliens,
            ..
        })
    ));
}

#[test]
fn firing_tells_from_where_the_shot_came_and_throwing_does_not() {
    let walk = Order::Move {
        unit: 1,
        path: vec![at(1, 1)],
    };
    let throw = Order::ThrowGrenade {
        unit: 2,
        at: at(2, 1),
    };
    let shoot = Order::Shoot { unit: 2, target: 1 };
    let watch = Order::Overwatch { unit: 2 };
    let miss = vec![100];
    // The soldier is 8 tiles away from the alien, and sees 3 tiles or 10. The second line is a shot
    // on overwatch, after a step.
    for (sight, orders, rolls, told) in [
        (3, vec![shoot.clone()], miss.clone(), Some(at(4, 1))),
        (
            3,
            vec![watch, Order::EndTurn {}, walk],
            miss.clone(),
            Some(at(5, 1)),
        ),
        (3, vec![throw], vec![], None),
        // Nobody is told where somebody is whom they see anyway.
        (10, vec![shoot], miss, None),
    ] {
        let mut target = soldier(1, at(0, 1));
        target.sight = sight;
        let mut fight = Fight::new(
            field(12, 3, vec![]),
            vec![target, alien(2, at(8, 1))],
            &rolls,
        );
        fight.end_turn();
        let events: Vec<_> = orders
            .into_iter()
            .flat_map(|each| fight.give(each))
            .collect();
        let revealed = events.iter().find_map(|event| {
            if let Event::UnitRevealed { at, .. } = event {
                Some(*at)
            } else {
                None
            }
        });
        assert_eq!(revealed, told);
        let known = fight
            .0
            .known(TeamId::Soldiers)
            .last_known()
            .get(&2)
            .copied();
        assert_eq!(known, told.or((sight == 10).then_some(at(8, 1))));
    }
}

#[test]
fn firing_ends_the_turn_of_a_unit_and_uses_ammunition() {
    let units = vec![soldier(1, at(1, 1)), alien(2, at(8, 1))];
    let mut fight = Fight::new(field(12, 3, vec![]), units, &[100]);
    fight.shoot(1, 2);
    let state = fight.0.unit(1).map(|unit| (unit.actions(), unit.ammo()));
    assert_eq!(state, Some((0, 3)));
}

#[test]
fn a_refused_order_says_the_first_reason_against_it() {
    // This brings everybody into another kind of trouble, to see which reason comes first:
    //
    // - Unit 1 has a weapon that needs 2 actions, and spends one of them on a step. It has no
    //   ammunition either.
    // - Unit 2 has no ammunition.
    // - Unit 3 has no actions left after its overwatch.
    // - Unit 4 is an alien, and cannot be seen from most of the map.
    // - Unit 5 is an alien whose grenade kills unit 6. It hurts unit 5 too, hence the 9 hp.
    // - There is no unit 9.
    let mut slow = soldier(1, at(1, 1));
    (slow.weapon.actions, slow.weapon.clip) = (2, 0);
    let mut empty = soldier(2, at(1, 2));
    empty.weapon.clip = 0;
    let mut weak = soldier(6, at(9, 0));
    weak.hp = 3;
    let mut near = alien(5, at(8, 1));
    near.hp = 9;
    let far = alien(4, at(18, 0));
    let units = vec![slow, empty, soldier(3, at(9, 2)), near, far, weak];
    let map = field(20, 3, vec![door(1, edge(12, 1, WEST_EDGE), false)]);
    let mut fight = Fight::new(map, units, &[]);
    fight.end_turn();
    fight.throw(5, at(9, 0));
    fight.end_turn();
    fight.walk(1, &[at(2, 1)]);
    let overwatch = |unit| Order::Overwatch { unit };
    fight.give(overwatch(3));

    for unit in [4, 6, 9] {
        let expected = format!("Unit {unit} cannot take orders now.");
        for order in [
            Order::Shoot { unit, target: 5 },
            overwatch(unit),
            Order::Reload { unit },
            Order::Move { unit, path: vec![] },
            Order::UseDoor { unit, door: 1 },
            Order::ThrowGrenade { unit, at: at(9, 1) },
        ] {
            assert_eq!(fight.refusal(order), expected);
        }
    }
    // With actions left, all of these but the overwatch would have another reason against them.
    for order in [
        Order::Shoot { unit: 3, target: 2 },
        overwatch(3),
        Order::Reload { unit: 3 },
        Order::Move {
            unit: 3,
            path: vec![],
        },
        Order::UseDoor { unit: 3, door: 9 },
        Order::ThrowGrenade {
            unit: 3,
            at: at(19, 0),
        },
    ] {
        assert_eq!(fight.refusal(order), "Unit 3 has no actions left.");
    }
    let mut shoot = |unit, target| fight.refusal(Order::Shoot { unit, target });
    // The shooter, a friend, somebody dead, an alien out of view, and nobody.
    for target in [2, 3, 6, 4, 9] {
        assert_eq!(shoot(2, target), "The target is not an enemy in view.");
    }
    assert_eq!(shoot(2, 5), "Unit 2 is out of ammunition.");
    assert_eq!(shoot(1, 5), "Unit 1 needs 2 actions to fire.");
    let watch = [1, 2].map(|unit| fight.refusal(overwatch(unit)));
    assert_eq!(
        watch,
        [
            "Unit 1 needs 2 actions to fire.",
            "Unit 2 is out of ammunition."
        ]
    );
}

#[test]
fn a_shot_needs_an_enemy_the_team_sees_within_sight_or_reach_and_an_open_line() {
    // How far the shooter sees, how far its weapon reaches, how far its teammate sees, and whether
    // there is a wall between the shooter and the other two. The alien is 14 tiles from the shooter
    // and 7 from the teammate.
    for (sight, reach, spotter, is_walled, is_fine) in [
        (14, 0, 0, false, true),
        (13, 0, 9, false, false),
        (9, 14, 9, false, true),
        (9, 13, 9, false, false),
        (9, 14, 3, false, false),
        (9, 14, 9, true, false),
        (14, 0, 9, true, false),
    ] {
        let mut shooter = soldier(1, at(1, 1));
        shooter.sight = sight;
        shooter.weapon.reach = reach;
        let mut teammate = soldier(3, at(8, 1));
        teammate.sight = spotter;
        let screen = (0..3_i32).map(|y| wall(1 + y.unsigned_abs(), edge(4, y, WEST_EDGE), HIGH));
        let map = field(18, 3, screen.filter(|_| is_walled).collect());
        let case = format!("{sight} {reach} {spotter} {is_walled}");

        let units = |x| vec![shooter.clone(), teammate.clone(), alien(2, at(x, 1))];
        let rolls: &[i32] = if is_fine { &[100] } else { &[] };
        let mut fight = Fight::new(map.clone(), units(15), rolls);
        if is_fine {
            fight.shoot(1, 2);
        } else {
            let refused = fight.refusal(Order::Shoot { unit: 1, target: 2 });
            // Only the teammate with a sight of 3 does not see the alien.
            let expected = if spotter == 3 {
                "The target is not an enemy in view."
            } else {
                "Unit 1 has no shot at Unit 2."
            };
            assert_eq!(refused, expected, "{case}");
        }
        // The same goes for a shot on overwatch, at an alien who steps onto that tile.
        let mut other = Fight::new(map, units(16), rolls);
        other.give(Order::Overwatch { unit: 1 });
        other.end_turn();
        let events = other.walk(2, &[at(15, 1)]);
        assert_eq!(shots(&events).len(), rolls.len(), "{case}");
        let is_watching = other.0.unit(1).map(Unit::is_on_overwatch);
        assert_eq!(is_watching, Some(!is_fine), "{case}");
    }
}

#[test]
#[should_panic(expected = "needs a tile at both ends.")]
fn there_are_no_odds_for_a_shot_at_a_place_without_a_tile() {
    let shooter = soldier(1, at(1, 1));
    let shooter = Shooter {
        aim: shooter.aim,
        sight: shooter.sight,
        weapon: &shooter.weapon,
    };
    _ = shot_odds(
        &grid(&field(4, 4, vec![])),
        shooter,
        at(1, 1),
        at(4, 1),
        false,
    );
}
