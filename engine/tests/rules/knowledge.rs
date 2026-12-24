//! What each team learns, remembers and forgets.

use xpired_engine::events::{Event, TeamId, UNKNOWN_UNIT};
use xpired_engine::map_data::{HIGH, ObstacleData, WEST_EDGE};

use crate::helpers::{Fight, alien, at, edge, field, soldier, wall};

/// Put a high wall across the first three rows of a map.
fn screen() -> Vec<ObstacleData> {
    let ids = (1..).zip(0..3);
    ids.map(|(id, y)| wall(id, edge(4, y, WEST_EDGE), HIGH))
        .collect()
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
        // Whatever a new field of the setup is, somebody has to decide whether a team may know it.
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
fn spotting_an_enemy_tells_where_and_how_it_is_now() {
    let units = vec![soldier(1, at(1, 0)), alien(2, at(7, 0))];
    let mut fight = Fight::new(field(8, 6, screen()), units, &[]);
    assert!(fight.0.view(TeamId::Soldiers).enemies().is_empty());
    fight.end_turn();
    fight.walk(2, &[at(7, 1), at(7, 2), at(6, 3), at(5, 4)]);
    let seen = fight.learned_by(TeamId::Soldiers).iter().find_map(|event| {
        let Event::EnemySighted { unit, hp, .. } = event else {
            return None;
        };
        Some((unit.id, *hp, unit.position))
    });
    // The soldier leans around nothing here, so it sees the alien once it is past the wall.
    let Some((2, 5, first)) = seen else {
        unreachable!("The alien walked into view.");
    };
    assert_ne!(first, at(7, 0));
    let view = fight.0.view(TeamId::Soldiers);
    let enemies: Vec<_> = view
        .enemies()
        .iter()
        .map(|enemy| (enemy.id(), enemy.position()))
        .collect();
    assert_eq!(enemies, [(2, at(5, 4))]);
}

#[test]
fn a_team_remembers_the_tile_behind_the_corner_until_it_looks_there() {
    let units = vec![soldier(1, at(1, 0)), alien(2, at(4, 4))];
    let mut fight = Fight::new(field(8, 6, screen()), units, &[]);
    fight.end_turn();
    fight.walk(2, &[at(4, 3), at(4, 2), at(4, 1)]);
    let known = |fight: &Fight| {
        fight
            .0
            .known(TeamId::Soldiers)
            .last_known()
            .get(&2)
            .copied()
    };
    let behind = known(&fight);
    assert!(fight.0.known(TeamId::Soldiers).spotted().is_empty());
    // At (4, 2) it could still be seen, because it could lean out from there.
    assert_eq!(behind, Some(at(4, 1)));
    // The alien leaves, and nobody notices. The soldier comes to look.
    fight.walk(2, &[at(5, 1), at(6, 0), at(7, 0)]);
    assert_eq!(known(&fight), behind);
    fight.end_turn();
    fight.walk(1, &[at(2, 1), at(3, 2), at(3, 3), at(4, 3)]);
    let is_there = fight.0.known(TeamId::Soldiers).sees(at(4, 1));
    assert!(is_there);
    assert_ne!(known(&fight), behind);
}

#[test]
fn a_shot_from_the_dark_tells_where_it_came_from_and_not_who_fired() {
    let mut far = alien(2, at(11, 0));
    far.sight = 12;
    let units = vec![soldier(1, at(0, 0)), far];
    let mut fight = Fight::new(field(12, 1, vec![]), units, &[100]);
    fight.end_turn();
    fight.shoot(2, 1);
    let known = fight.0.known(TeamId::Soldiers);
    let learned = fight.learned_by(TeamId::Soldiers);
    let shot = learned.iter().find_map(|event| {
        let Event::ShotFired { unit, .. } = event else {
            return None;
        };
        Some(*unit)
    });
    assert_eq!(shot, Some(UNKNOWN_UNIT));
    assert!(learned.contains(&Event::UnitRevealed {
        team: TeamId::Soldiers,
        unit: UNKNOWN_UNIT,
        at: at(11, 0),
    }));
    assert_eq!(known.last_known().get(&2), Some(&at(11, 0)));
    // Its orders stay secret.
    let is_order = |event: &&Event| {
        matches!(
            event,
            Event::OrderGiven {
                team: TeamId::Aliens,
                ..
            }
        )
    };
    assert_eq!(learned.iter().filter(is_order).count(), 0);
}

#[test]
fn a_team_does_not_learn_that_it_hurt_somebody_unseen() {
    let mut blind = soldier(1, at(0, 0));
    blind.sight = 4;
    let units = vec![blind, alien(2, at(5, 0))];
    let mut fight = Fight::new(field(12, 1, vec![]), units, &[]);
    fight.throw(1, at(4, 0));
    assert_eq!(fight.hp(2), 2);
    let hurt = Event::UnitDamaged {
        unit: 2,
        amount: 3,
        hp: 2,
    };
    assert!(fight.learned_by(TeamId::Aliens).contains(&hurt));
    assert!(!fight.learned_by(TeamId::Soldiers).contains(&hurt));
}

#[test]
fn a_tile_out_of_view_keeps_the_time_when_it_was_seen_last() {
    let mut short = soldier(1, at(0, 0));
    short.sight = 2;
    let units = vec![short, alien(2, at(11, 0))];
    let mut fight = Fight::new(field(12, 1, vec![]), units, &[]);
    assert!(fight.0.known(TeamId::Soldiers).last_seen().is_empty());
    let events_before = fight.events().len();
    fight.walk(1, &[at(1, 0), at(2, 0), at(3, 0)]);
    let seen: Vec<_> = fight.0.known(TeamId::Soldiers).last_seen().iter().collect();
    // The order and the last step are recorded before the tile is lost.
    let last_step = fight
        .events()
        .iter()
        .rposition(|event| matches!(event, Event::UnitMoved { .. }));
    assert_eq!(seen, [(&at(0, 0), &last_step.map_or(0, |step| step + 1))]);
    assert!(events_before < fight.events().len());
}

#[test]
fn printing_what_a_team_sees_gives_no_secret_of_an_enemy_away() {
    let mut enemy = alien(2, at(7, 0));
    enemy.name = "Secret name".to_owned();
    enemy.weapon.clip = 777;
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
    for printed in [format!("{enemy:?}"), format!("{view:?}")] {
        assert!(printed.contains("Enemy { id: 2"), "{printed}");
        assert!(!printed.contains("Secret"), "{printed}");
        assert!(!printed.contains("888"), "{printed}");
    }
    let printed = format!("{enemy:?}");
    assert!(!printed.contains("ammo") && !printed.contains("thrown"));
}
