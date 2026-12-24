//! What nobody can see or do from outside of a battle.
#![expect(
    clippy::panic_in_result_fn,
    reason = "An assertion says best what a test expected"
)]

use std::error::Error;

use super::Battle;
use super::battlefield::unit::Unit;
use super::terrain_grid::PendingCollapse;
use crate::bots::play;
use crate::events::{Event, TeamId};
use crate::map_data::Position;
use crate::scenario::new_battle;
use crate::seed::Seed;

type Outcome = Result<(), Box<dyn Error>>;

/// Start a battle in which two of the aliens are a team of their own.
fn three_teams(seed: u32) -> Result<Battle, Box<dyn Error>> {
    let mut setup = new_battle(Seed::from(seed))?;
    let mut aliens: Vec<_> = setup.units.iter_mut().collect();
    aliens.retain(|unit| unit.team == TeamId::Aliens);
    for unit in aliens.into_iter().take(2) {
        unit.team = TeamId::Others;
    }
    Ok(Battle::new(setup)?.0)
}

#[test]
fn a_unit_moves_only_to_a_tile_that_is_there_and_free() -> Outcome {
    let (mut battle, _) = Battle::new(new_battle(Seed::from(1))?)?;
    let [first, second, ..] = battle.units()[..] else {
        return Err("There are more than two units.".into());
    };
    let (id, start, taken) = (first.id(), first.position(), second.position());
    let grid = battle.grid();
    let blocked = grid.spots().iter().find(|spot| !spot.is_standable());
    let blocked = blocked.ok_or("Something stands on the map.")?.position();
    let mut free = grid.spots().iter().filter(|spot| spot.is_standable());
    let free = free.find(|spot| battle.state.battlefield.unit_at(spot.position()).is_none());
    let free = free.ok_or("There is room on the map.")?.position();
    let missing = Position { x: -1, ..start };

    let battlefield = &mut battle.state.battlefield;
    for tile in [taken, blocked, missing] {
        assert!(!battlefield.move_unit(id, tile), "{tile:?}");
        let at = battlefield.unit(id).map(Unit::position);
        assert_eq!(at, Some(start));
    }
    assert!(battlefield.move_unit(id, free));
    assert_eq!(battlefield.unit_at(free).map(Unit::id), Some(id));
    assert!(battlefield.unit_at(start).is_none());
    Ok(())
}

#[test]
fn whoever_dies_is_no_unit_any_more_and_can_still_be_found() -> Outcome {
    let (mut battle, _) = Battle::new(new_battle(Seed::from(1))?)?;
    let first = *battle.units().first().ok_or("Somebody fights.")?;
    let (id, at, hp) = (first.id(), first.position(), first.hp());
    let team = battle.team_of(id);
    let battlefield = &mut battle.state.battlefield;
    assert_eq!(battlefield.hurt(id, hp - 1), Some(1));
    assert_eq!(battlefield.hurt(id, 5), Some(0));
    // Nobody dies twice.
    assert_eq!(battlefield.hurt(id, 5), None);
    assert!(battle.unit(id).is_none());
    assert!(battle.state.battlefield.unit_at(at).is_none());
    assert_eq!(battle.team_of(id), team);
    let fallen: Vec<_> = battle
        .fallen()
        .map(|each| (each.id(), each.position()))
        .collect();
    assert_eq!(fallen, [(id, at)]);
    Ok(())
}

#[test]
fn what_a_team_remembers_on_a_roof_comes_down_with_it() -> Outcome {
    let (mut battle, _) = Battle::new(new_battle(Seed::from(1))?)?;
    let mut buildings = battle.grid().buildings().iter();
    let (number, roof, supports) = buildings
        .find_map(|(&number, building)| {
            let structure = building.structure();
            let roof = structure.tiles.iter().find(|tile| tile.level > 0)?;
            Some((number, *roof, structure.supports.clone()))
        })
        .ok_or("Some building has a roof.")?;
    let enemy = battle.state.battlefield.enemy_units(TeamId::Soldiers);
    let enemy = enemy.first().ok_or("There are aliens.")?.id();

    let battlefield = &mut battle.state.battlefield;
    for support in supports {
        battlefield.damage(support, i32::MAX);
    }
    let pending = PendingCollapse::new(TeamId::Aliens, enemy);
    assert!(battlefield.weaken(pending).contains(&number));
    // Nobody looks around here, so this is all that the team has to go by.
    battlefield
        .knowledge_mut(TeamId::Soldiers)
        .locate(enemy, roof);
    assert!(battlefield.collapse(number).is_some());
    let known = battlefield.knowledge(TeamId::Soldiers).last_known();
    let known = known.get(&enemy).copied();
    assert_ne!(known, Some(roof));
    assert_eq!(known, battlefield.grid().landing(roof, |_| false));
    Ok(())
}

#[test]
fn a_third_team_has_its_turn_and_its_enemies_like_the_others() -> Outcome {
    let all = [TeamId::Soldiers, TeamId::Aliens, TeamId::Others];
    let (mut kills, mut kills_by_others) = (0, 0);
    for seed in 0..12 {
        let mut battle = three_teams(seed)?;
        let battlefield = &battle.state.battlefield;
        assert_eq!(battlefield.teams(), all);
        let before = all.map(|team| battlefield.team_before(team));
        assert_eq!(before, [TeamId::Others, TeamId::Soldiers, TeamId::Aliens]);
        for team in all {
            let mut enemies = battlefield.enemies_of(team);
            assert!(enemies.all(|enemy| enemy != team));
            let ids: Vec<u32> = battlefield
                .enemy_units(team)
                .iter()
                .map(|unit| unit.id())
                .collect();
            assert!(ids.is_sorted());
            assert_eq!(
                ids.len() + battlefield.units_of(team).count(),
                battle.units().len()
            );
        }

        let steps = play(&mut battle)?;
        assert!(battle.is_over());
        let events = steps.iter().flat_map(|(outcome, _)| &outcome.events);
        let mut turns = vec![(1, TeamId::Soldiers)];
        for event in events {
            if let Event::TurnStarted { turn, team } = *event {
                turns.push((turn, team));
            }
            if let Event::UnitKilled { unit, by } = *event {
                assert_ne!(battle.team_of(unit), battle.team_of(by));
                kills += 1;
                kills_by_others += i32::from(battle.team_of(by) == Some(TeamId::Others));
            }
        }
        let expected = (1..).flat_map(|turn| all.map(|team| (turn, team)));
        let expected: Vec<_> = expected.take(turns.len()).collect();
        assert_eq!(turns, expected);
        // The battle goes on as long as two teams are left.
        let left = battle.teams_left();
        assert!(left.len() < 2 || battle.turn() > battle.setup().max_turns);
        for team in all {
            let learned = steps
                .iter()
                .flat_map(|(outcome, _)| outcome.learned_by(team));
            let is_secret = |event: &Event| matches!(event, Event::OrderGiven { team: giver, .. } if *giver != team);
            assert_eq!(learned.filter(|event| is_secret(event)).count(), 0);
        }
    }
    assert!(
        kills_by_others > 0 && kills > kills_by_others,
        "{kills}, {kills_by_others}"
    );
    Ok(())
}
