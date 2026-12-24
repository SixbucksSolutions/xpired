//! What nobody can see or do from outside of a battle.
#![expect(
    clippy::panic_in_result_fn,
    reason = "An assertion says best what a test expected"
)]

use std::error::Error;

use super::Battle;
use crate::bots::play;
use crate::events::{Event, TeamId};
use crate::scenario::new_battle;
use crate::seed::Seed;

type Outcome = Result<(), Box<dyn Error>>;

/// Make a battle in which two of the five aliens are a team of their own. No battle of the game has
/// three teams yet, but nothing in the sim engine may count on there being two.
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
fn a_third_team_has_its_turn_and_its_enemies_like_the_others() -> Outcome {
    let all = [TeamId::Soldiers, TeamId::Aliens, TeamId::Others];
    let (mut kills, mut kills_by_others) = (0, 0);
    for seed in 0..3 {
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
        // A battle ends when fewer than two teams are left, or when time runs out.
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
