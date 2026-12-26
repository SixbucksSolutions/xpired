use xpired_engine::events::{Event, Order, ShotResult, TeamId, UNKNOWN_UNIT, UnitSetup};
use xpired_engine::map_data::{HIGH, NORTH_EDGE, ObstacleData, Position, UNBREAKABLE, WEST_EDGE};

use crate::helpers::{
    Fight, alien, at, door, edge, field, floor, from_both_sides, hut, names, other_team, soldier,
    upstairs, wall, without_tiles,
};

/// Close off the rows 0 to 2 of a map between the columns 3 and 4.
fn screen() -> Vec<ObstacleData> {
    let ids = (1..).zip(0..3);
    ids.map(|(id, y)| wall(id, edge(4, y, WEST_EDGE), HIGH))
        .collect()
}

fn sees_only(sight: u32, mut unit: UnitSetup) -> UnitSetup {
    unit.sight = sight;
    unit
}

fn with_hp(hp: i32, mut unit: UnitSetup) -> UnitSetup {
    unit.hp = hp;
    unit
}

fn remembered(fight: &Fight, team: TeamId, enemy: u32) -> Option<Position> {
    let known = fight.0.known(team).last_known();
    known.get(&enemy).copied()
}

/// Return what the soldiers learned from the last order, apart from the tiles in view.
fn news(fight: &Fight) -> Vec<Event> {
    news_of(fight, TeamId::Soldiers)
}

fn news_of(fight: &Fight, team: TeamId) -> Vec<Event> {
    let last = fight.1.last();
    last.map_or_else(Vec::new, |each| without_tiles(each.learned_by(team)))
}

#[test]
fn a_team_is_told_how_the_battle_starts_without_the_seed_and_the_enemies() {
    let units = vec![
        alien(5, at(7, 0)),
        soldier(3, at(1, 0)),
        soldier(1, at(1, 1)),
    ];
    let fight = Fight::new(field(8, 6, screen()), units, &[]);
    for (team, ids) in [(TeamId::Soldiers, vec![3, 1]), (TeamId::Aliens, vec![5])] {
        let learned = fight.learned_by(team);
        let Some(Event::TeamBriefed(briefing)) = learned.first() else {
            unreachable!("A team is told first how the battle starts.");
        };
        let found: Vec<u32> = briefing.units.iter().map(|unit| unit.id).collect();
        assert_eq!((briefing.team, found), (team, ids));
        // Everything else has to be the same as in the setup. So a new field of the setup fails
        // here, until somebody decides whether a team may know it.
        let told = serde_json::to_value(briefing).unwrap_or_default();
        let mut told = told.as_object().cloned().unwrap_or_default();
        let setup = serde_json::to_value(fight.0.setup()).unwrap_or_default();
        let mut setup = setup.as_object().cloned().unwrap_or_default();
        assert!(told.remove("side").is_some() && setup.remove("seed").is_some());
        assert!(told.remove("units").is_some() && setup.remove("units").is_some());
        assert_eq!(told, setup);
        let is_start = |event: &Event| matches!(event, Event::BattleStarted { .. });
        assert!(!learned.iter().any(is_start));
    }
}

#[test]
fn a_team_sees_new_tiles_first_and_then_enemies_by_id_and_soldiers_come_first() {
    // When unit 1 takes its step, alien 3 in the west goes out of view, and the aliens 2 and 4 come
    // into view. Unit 2 sees the soldier too. The others see nothing but their own tile.
    let units = vec![
        sees_only(0, alien(4, at(9, 5))),
        sees_only(0, alien(3, at(2, 5))),
        sees_only(3, alien(2, at(8, 3))),
        sees_only(3, soldier(1, at(5, 5))),
    ];
    let mut fight = Fight::new(field(12, 12, vec![]), units, &[]);
    let events = fight.walk(1, &[at(6, 5)]);
    let is_change = |event: &Event| {
        matches!(
            event,
            Event::SightChanged {
                team: TeamId::Soldiers,
                ..
            }
        )
    };
    assert!(events.get(2).is_some_and(is_change));
    let team = TeamId::Soldiers;
    let expected = [
        Event::UnitSpotted { team, unit: 2 },
        Event::UnitLost { team, unit: 3 },
        Event::UnitSpotted { team, unit: 4 },
        Event::UnitSpotted {
            team: TeamId::Aliens,
            unit: 1,
        },
    ];
    assert_eq!(events.get(3..), Some(expected.as_slice()));
}

#[test]
fn tiles_that_come_into_view_have_numbers_that_count_rows_and_then_levels() {
    let mut map = field(4, 3, vec![]);
    // The number of a tile is x + width × (y + height × level). For this one, it is 3 + 4 × (1 + 3
    // × 1) = 19.
    map.tiles.push(floor(upstairs(3, 1, 1), 8));
    let units = vec![
        sees_only(1, soldier(1, at(1, 1))),
        sees_only(0, alien(2, upstairs(3, 1, 1))),
    ];
    let mut fight = Fight::new(map, units, &[]);
    let start = Event::SightChanged {
        team: TeamId::Aliens,
        gained: vec![19],
        lost: vec![],
    };
    assert_eq!(fight.events().last(), Some(&start));
    let change = Event::SightChanged {
        team: TeamId::Soldiers,
        gained: vec![2, 7, 10, 19],
        lost: vec![1, 4, 9],
    };
    assert_eq!(fight.walk(1, &[at(2, 1)]).get(2), Some(&change));
}

/// Return what the soldiers are told of an order for alien 2, when they see this far. The orders in
/// `before` come first. This also checks that the aliens learn everything about their own order,
/// apart from what is meant for the soldiers alone.
fn told_about(sight: u32, before: &[Order], order: &Order, rolls: &[i32]) -> Vec<Event> {
    let units = vec![
        sees_only(sight, with_hp(99, soldier(1, at(2, 5)))),
        sees_only(sight, with_hp(2, soldier(3, at(2, 8)))),
        with_hp(99, alien(2, at(6, 5))),
        with_hp(3, alien(4, at(9, 2))),
    ];
    let shed = door(1, edge(6, 6, NORTH_EDGE), false);
    let mut fight = Fight::new(field(12, 12, vec![shed]), units, rolls);
    fight.end_turn();
    for each in before {
        fight.give(each.clone());
    }
    let mut theirs = fight.give(order.clone());
    theirs.retain(|event| {
        !matches!(
            event,
            Event::SightChanged { team, .. } | Event::UnitRevealed { team, .. }
            if *team == TeamId::Soldiers
        )
    });
    let told = fight.1.last().map(|each| each.learned_by(TeamId::Aliens));
    assert_eq!(told, Some(theirs.as_slice()));
    news(&fight)
}

/// Far enough for the soldiers to see both aliens. With 0, they see neither.
const FAR: u32 = 12;

#[test]
fn what_an_enemy_out_of_view_does_quietly_goes_unnoticed() {
    let (path, to) = (vec![at(7, 5)], at(7, 5));
    let shoot = Order::Shoot { unit: 2, target: 1 };
    // A shot, so that there is something to reload, and then two turns end.
    let empty = [shoot, Order::EndTurn {}, Order::EndTurn {}];
    let cases: [(&[Order], Order, &[i32], Event); 3] = [
        (
            &[],
            Order::Move { unit: 2, path },
            &[],
            Event::UnitMoved { unit: 2, to },
        ),
        (
            &[],
            Order::Overwatch { unit: 2 },
            &[],
            Event::OverwatchSet { unit: 2 },
        ),
        (
            &empty,
            Order::Reload { unit: 2 },
            &[100],
            Event::Reloaded { unit: 2 },
        ),
    ];
    for (before, order, rolls, seen) in cases {
        assert_eq!(told_about(FAR, before, &order, rolls), [seen]);
        assert_eq!(told_about(0, before, &order, rolls), []);
    }
    // Everybody knows whose turn it is.
    let (turn, team) = (2, TeamId::Soldiers);
    for sight in [FAR, 0] {
        let told = told_about(sight, &[], &Order::EndTurn {}, &[]);
        assert_eq!(told, [Event::TurnStarted { turn, team }]);
    }
}

#[test]
fn everybody_notices_doors_shots_and_explosions_but_not_who_did_it_out_of_view() {
    for (sight, by) in [(FAR, 2), (0, UNKNOWN_UNIT)] {
        let told = |order, rolls: &[i32]| told_about(sight, &[], &order, rolls);
        let opened = Event::DoorUsed {
            unit: by,
            door: 1,
            is_open: true,
        };
        assert_eq!(told(Order::UseDoor { unit: 2, door: 1 }, &[]), [opened]);

        // Of the shot at a soldier, they learn who was hit, and who died of it. Whoever does not see the
        // shooter learns only from where the shot came into view. Here that is the tile right beside the
        // target.
        let is_seen = by != UNKNOWN_UNIT;
        let start = if is_seen { at(6, 5) } else { at(3, 8) };
        let mut expected = vec![Event::ShotFired {
            unit: by,
            target: 3,
            start,
            end: at(2, 8),
            reaction: false,
            chance: is_seen.then_some(70),
            cover: is_seen.then_some(0),
            flanked: is_seen.then_some(true),
            roll: is_seen.then_some(1),
            result: ShotResult::Hit,
        }];
        if by == UNKNOWN_UNIT {
            expected.push(Event::UnitRevealed {
                team: TeamId::Soldiers,
                unit: by,
                at: start,
            });
        }
        let (unit, amount, hp) = (3, 2, 0);
        expected.push(Event::UnitDamaged { unit, amount, hp });
        expected.push(Event::UnitKilled { unit, by });
        let shoot = Order::Shoot { unit: 2, target: 3 };
        assert_eq!(told(shoot, &[1, 100, 2]), expected);

        // The grenade kills an alien, which nobody notices who does not see it.
        let throw = Order::ThrowGrenade {
            unit: 2,
            at: at(11, 2),
        };
        let explosion = told(throw, &[]);
        let is_theirs = |event: &Event| {
            matches!(event, Event::GrenadeExploded { unit, at: middle, .. }
                if (*unit, *middle) == (by, at(11, 2)))
        };
        assert!(explosion.first().is_some_and(is_theirs));
        let (unit, amount, hp) = (4, 3, 0);
        let death = [
            Event::UnitDamaged { unit, amount, hp },
            Event::UnitKilled { unit, by },
        ];
        let expected = if by == UNKNOWN_UNIT { &[] } else { &death[..] };
        assert_eq!(explosion.get(1..), Some(expected));
    }
}

#[test]
fn spotting_an_enemy_tells_where_and_how_it_is_now() {
    let enemy = sees_only(0, alien(2, at(9, 0)));
    let units = vec![sees_only(3, soldier(1, at(0, 0))), enemy.clone()];
    let mut fight = Fight::new(field(12, 1, vec![]), units, &[]);
    fight.end_turn();
    fight.walk(2, &[at(8, 0)]);
    // It throws at its own feet, and has 2 of its 5 hp left when it is spotted.
    fight.throw(2, at(8, 0));
    fight.end_turn();
    fight.end_turn();
    fight.give(Order::Overwatch { unit: 2 });
    fight.end_turn();
    fight.walk(1, &[1, 2, 3, 4, 5].map(|x| at(x, 0)));
    let sighted = Event::EnemySighted {
        team: TeamId::Soldiers,
        unit: Box::new(UnitSetup {
            position: at(8, 0),
            ..enemy
        }),
        hp: 2,
        overwatch: true,
    };
    assert_eq!(news(&fight).last(), Some(&sighted));
    let view = fight.0.view(TeamId::Soldiers);
    let enemies = view.enemies().iter();
    let enemies = enemies.map(|enemy| (enemy.id(), enemy.hp(), enemy.is_on_overwatch()));
    assert_eq!(enemies.collect::<Vec<_>>(), [(2, 2, true)]);
}

/// Let an alien walk north behind a wall that nothing breaks, and lose sight of it there.
fn behind_the_corner() -> Fight {
    let mut walls = screen();
    for wall in &mut walls {
        (wall.toughness, wall.hp) = (UNBREAKABLE, 0);
    }
    let units = vec![
        sees_only(5, soldier(1, at(1, 0))),
        with_hp(3, alien(2, at(4, 4))),
        alien(3, at(11, 0)),
    ];
    let mut fight = Fight::new(field(12, 6, walls), units, &[]);
    fight.end_turn();
    fight.walk(2, &[at(4, 3), at(4, 2), at(4, 1)]);
    fight
}

#[test]
fn a_team_remembers_the_tile_behind_the_corner_until_it_looks_there() {
    let mut fight = behind_the_corner();
    let team = TeamId::Soldiers;
    // At (4, 2) it could still be seen, because it could lean out from there. Whoever watches the
    // last step knows where it leads.
    let step = |to| Event::UnitMoved { unit: 2, to };
    let expected = [
        step(at(4, 3)),
        step(at(4, 2)),
        step(at(4, 1)),
        Event::UnitLost { team, unit: 2 },
    ];
    assert_eq!(news(&fight), expected);
    assert_eq!(remembered(&fight, team, 2), Some(at(4, 1)));
    // The alien leaves, and nobody notices. Then the soldier comes to look.
    fight.walk(2, &[at(5, 0), at(6, 0), at(7, 0), at(8, 0), at(9, 0)]);
    assert_eq!(news(&fight), []);
    fight.end_turn();
    fight.walk(1, &[at(2, 1), at(3, 1)]);
    assert!(!fight.0.known(team).sees(at(4, 1)));
    assert_eq!(remembered(&fight, team, 2), Some(at(4, 1)));
    fight.walk(1, &[at(3, 2), at(3, 3), at(4, 3)]);
    assert!(fight.0.known(team).sees(at(4, 1)));
    assert!(!fight.0.known(team).spotted().contains(&2));
    assert_eq!(remembered(&fight, team, 2), None);
}

#[test]
fn a_team_forgets_an_enemy_who_dies_and_is_not_told_of_it() {
    let mut fight = behind_the_corner();
    let events = fight.throw(2, at(4, 1));
    assert!(events.contains(&Event::UnitKilled { unit: 2, by: 2 }));
    let explosion = news(&fight);
    assert!(matches!(
        explosion.as_slice(),
        [Event::GrenadeExploded {
            unit: UNKNOWN_UNIT,
            ..
        }]
    ));
    assert_eq!(remembered(&fight, TeamId::Soldiers, 2), None);
}

#[test]
fn a_soldier_who_dies_in_the_blast_that_opens_a_wall_still_tells_what_is_behind_it() {
    // The soldier throws the grenade at their own feet, right in front of the wall. It breaks the
    // wall and kills them. The other soldier sees only their own tile.
    let units = vec![
        with_hp(3, soldier(1, at(3, 1))),
        sees_only(0, soldier(3, at(0, 0))),
        alien(2, at(7, 1)),
    ];
    let mut fight = Fight::new(field(8, 3, screen()), units, &[]);
    let events = without_tiles(&fight.throw(1, at(3, 1)));
    let team = TeamId::Soldiers;
    let (unit, amount, hp) = (1, 3, 0);
    let expected = [
        Event::UnitSpotted { team, unit: 2 },
        Event::UnitSpotted {
            team: TeamId::Aliens,
            unit: 1,
        },
        Event::UnitSpotted {
            team: TeamId::Aliens,
            unit: 3,
        },
        Event::UnitDamaged { unit, amount, hp },
        Event::UnitKilled { unit, by: 1 },
        Event::UnitLost { team, unit: 2 },
    ];
    assert!(events.ends_with(&expected), "{events:?}");
    assert_eq!(remembered(&fight, team, 2), Some(at(7, 1)));
}

#[test]
fn a_team_learns_of_a_death_in_a_building_only_if_it_saw_the_enemy_there() {
    // Unit 3 is on the roof. Its enemy 4 stands where it can see that, or is too short-sighted.
    for is_seen in [true, false] {
        let units = [
            sees_only(3, soldier(1, at(0, 4))),
            sees_only(if is_seen { 9 } else { 1 }, soldier(4, at(0, 9))),
            sees_only(0, alien(3, upstairs(5, 5, 1))),
            sees_only(0, alien(2, at(11, 0))),
        ];
        for (team, mut fight) in from_both_sides(&hut(12), &units) {
            fight.throw(1, at(3, 4));
            fight.end_turn();
            assert_eq!(fight.0.known(team).spotted().contains(&3), is_seen);
            let events = fight.end_turn();
            let (unit, amount, hp) = (3, 5, 0);
            let damage = Event::UnitDamaged { unit, amount, hp };
            let death = Event::UnitKilled { unit, by: 1 };
            assert!(events.contains(&death));
            let mut expected = if is_seen { vec![damage, death] } else { vec![] };
            expected.push(Event::TurnStarted { turn: 2, team });
            let told: Vec<Event> = news_of(&fight, team).into_iter().skip(1).collect();
            assert_eq!(told, expected);
            // The team of the dead sees nobody, so it does not learn who it was.
            let by = UNKNOWN_UNIT;
            let learned = fight.learned_by(other_team(team));
            assert!(learned.contains(&Event::UnitKilled { unit, by }));
        }
    }
}

#[test]
fn a_team_forgets_whom_it_last_knew_in_a_building_that_collapses() {
    // Unit 3 is on the roof, unit 4 on the ground floor and unit 5 beside the hut. Their enemy 6 sees
    // them and goes away. Then unit 4 leaves, and nobody notices.
    let units = [
        sees_only(3, soldier(1, at(0, 4))),
        sees_only(7, soldier(6, at(5, 11))),
        alien(3, upstairs(5, 5, 1)),
        alien(4, at(5, 4)),
        alien(5, at(5, 6)),
    ];
    for (team, mut fight) in from_both_sides(&hut(12), &units) {
        let known = |fight: &Fight| [3, 4, 5].map(|enemy| remembered(fight, team, enemy));
        fight.walk(6, &[6, 7, 8, 9, 10, 11].map(|x| at(x, 11)));
        fight.throw(1, at(3, 4));
        fight.end_turn();
        fight.walk(4, &[at(5, 3), at(6, 2), at(7, 1)]);
        assert_eq!(fight.0.known(team).spotted().len(), 0);
        let before = [Some(upstairs(5, 5, 1)), Some(at(5, 4)), Some(at(5, 6))];
        assert_eq!(known(&fight), before);
        fight.end_turn();
        // The grenade did 3 damage to unit 4 before it left.
        assert_eq!((fight.hp(3), fight.hp(4)), (0, 2));
        assert_eq!(known(&fight), [None, None, Some(at(5, 6))], "{team:?}");
        // Nothing says that somebody was forgotten, or that somebody died.
        let expected = ["BuildingCollapsed", "TurnStarted"];
        assert_eq!(names(&news_of(&fight, team)), expected);
    }
}

#[test]
fn a_tile_out_of_view_keeps_the_time_when_it_was_seen_last() {
    let mut short = soldier(1, at(0, 0));
    short.sight = 2;
    let units = vec![short, alien(2, at(11, 0))];
    let mut fight = Fight::new(field(12, 1, vec![]), units, &[]);
    assert!(fight.0.known(TeamId::Soldiers).last_seen().is_empty());
    fight.walk(1, &[at(1, 0), at(2, 0), at(3, 0)]);
    let seen: Vec<_> = fight.0.known(TeamId::Soldiers).last_seen().iter().collect();
    // The time is a number of events. Everything up to the last step has happened before the tile
    // is lost, so it is the place of that step in the list, plus 1.
    let last_step = fight
        .events()
        .iter()
        .rposition(|event| matches!(event, Event::UnitMoved { .. }));
    let time = last_step.map_or(0, |step| step + 1);
    assert_eq!(seen, [(&at(0, 0), &time)]);
    // Later steps change nothing about that, while the tile stays out of view or when it comes back
    // into view.
    fight.walk(1, &[at(4, 0)]);
    let last_seen = |fight: &Fight| {
        let known = fight.0.known(TeamId::Soldiers).last_seen();
        known.get(&at(0, 0)).copied()
    };
    assert_eq!(last_seen(&fight), Some(time));
    fight.end_turn();
    fight.end_turn();
    fight.walk(1, &[at(3, 0), at(2, 0)]);
    assert!(fight.0.known(TeamId::Soldiers).sees(at(0, 0)));
    assert_eq!(last_seen(&fight), Some(time));
}

#[test]
fn printing_what_a_team_sees_gives_no_secret_of_an_enemy_away() {
    let mut enemy = alien(2, at(7, 0));
    enemy.name = "Secret name".to_owned();
    if let Some(grenade) = enemy.grenades.first_mut() {
        grenade.name = "Secret grenade".to_owned();
    }
    let units = vec![soldier(1, at(0, 0)), enemy, alien(888, at(11, 0))];
    let fight = Fight::new(field(12, 1, vec![]), units, &[]);
    let view = fight.0.view(TeamId::Soldiers);
    let [enemy] = view.enemies() else {
        unreachable!("One of the two is close enough to be seen.");
    };
    assert_eq!((enemy.id(), enemy.hp()), (2, 5));
    assert!(!enemy.is_on_overwatch());
    // This is everything that may be printed of an enemy. How many shots and grenades it has left
    // is not in it, so whoever adds a field has to decide here whether a team may know it.
    let (position, shooter) = (enemy.position(), enemy.shooter());
    let expected = format!(
        "Enemy {{ id: 2, position: {position:?}, hp: 5, is_on_overwatch: false, \
         shooter: {shooter:?}, .. }}"
    );
    assert_eq!(format!("{enemy:?}"), expected);
    let printed = format!("{view:?}");
    assert!(printed.contains(&expected), "{printed}");
    for secret in ["Secret", "888"] {
        assert!(!printed.contains(secret), "{printed}");
    }
}
