//! What nobody can see or do from outside of a battle.
#![expect(
    clippy::panic_in_result_fn,
    reason = "An assertion says best what a test expected"
)]

use std::error::Error;
use std::panic::{AssertUnwindSafe, catch_unwind};

use super::Battle;
use super::battlefield::unit::Unit;
use super::referee::Referee;
use super::senses::number_of;
use crate::bots::play;
use crate::events::{Event, Order, TeamId};
use crate::map_data::Position;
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

/// Something that only a mistake in our own code can do.
type Mistake = fn(&mut Battle);

/// Each line has a mistake, and a part of what the sim engine says when it stops because of it.
///
/// They are about the battle with the seed 1. The soldiers move first there, unit 1 is a soldier, unit 5
/// is an alien, obstacle 2 is no door, and there is a building with the number 0.
const MISTAKES: [(Mistake, &str); 17] = [
    (
        |it| _ = it.known(TeamId::Others),
        "The team Others is not in this battle.",
    ),
    (|it| _ = it.living(99), "Unit 99 has to be alive"),
    (|it| _ = it.team_with(99), "Unit 99 is on no team"),
    (
        |it| it.state.battlefield.change(99, Unit::reload),
        "Unit 99 cannot change",
    ),
    (
        |it| _ = it.state.battlefield.hurt(99, 1),
        "Unit 99 cannot be hurt",
    ),
    (
        |it| _ = it.state.battlefield.damage(9_999, 1),
        "Obstacle 9999 cannot be damaged",
    ),
    (
        |it| _ = it.grid().standing(9_999),
        "Obstacle 9999 has to be there",
    ),
    (
        |it| _ = it.state.battlefield.use_door(2),
        "Obstacle 2 cannot be opened or closed",
    ),
    (
        |it| drop(it.state.battlefield.collapse(99)),
        "Building 99 cannot collapse",
    ),
    (
        |it| drop(it.state.battlefield.collapse(0)),
        "Building 0 collapses, and nobody",
    ),
    (
        |it| it.state.battlefield.change(5, Unit::use_one_action),
        "without any actions left",
    ),
    (
        |it| (0..100).for_each(|_| it.state.battlefield.change(1, Unit::use_one_shot)),
        "fires with an empty weapon",
    ),
    (
        |it| {
            (0..100).for_each(|_| {
                _ = it.next_grenade(1);
                it.state.battlefield.change(1, Unit::use_one_grenade);
            });
        },
        "Unit 1 throws a grenade, but it has none left.",
    ),
    // `carry_out` does not look whether `check` has allowed an order.
    (
        |it| Referee::new(it).carry_out(Order::Overwatch { unit: 99 }),
        "Unit 99 cannot change",
    ),
    (
        |it| {
            Referee::new(it).carry_out(Order::Shoot {
                unit: 1,
                target: 99,
            });
        },
        "Unit 99 has to be alive",
    ),
    (
        |it| {
            Referee::new(it).carry_out(Order::UseDoor {
                unit: 1,
                door: 9_999,
            });
        },
        "Obstacle 9999 has to be there",
    ),
    (
        |_| {
            _ = number_of(
                Position {
                    x: 0,
                    y: 0,
                    level: 1_100,
                },
                (2_000, 2_000),
            );
        },
        "has no number on a map of 2000 by 2000 tiles.",
    ),
];

#[test]
fn a_mistake_in_our_own_code_stops_the_battle_and_says_what_was_wrong() -> Outcome {
    let (battle, _) = Battle::new(new_battle(Seed::from(1))?)?;
    for (mistake, expected) in MISTAKES {
        let mut copy = battle.clone();
        // Nobody looks at the copy again, so it does not matter that it can be half changed.
        let end = catch_unwind(AssertUnwindSafe(|| mistake(&mut copy)));
        let said = end.err().ok_or(expected)?;
        // The text of a panic is a `String` when something was put into it, and a `&str` otherwise.
        let fixed = said.downcast_ref::<&str>().copied();
        let text = said.downcast_ref::<String>().map(String::as_str);
        let text = text.or(fixed).ok_or(expected)?;
        assert!(text.contains(expected), "{expected:?} is not in {text:?}");
    }
    Ok(())
}

#[test]
fn whoever_died_from_a_fall_is_not_hurt_again() -> Outcome {
    // The roof can come down on somebody who is dead already. That is no mistake.
    let (mut battle, _) = Battle::new(new_battle(Seed::from(1))?)?;
    let battlefield = &mut battle.state.battlefield;
    assert_eq!(battlefield.hurt(1, 1_000), Some(0));
    assert_eq!(battlefield.hurt(1, 1_000), None);
    assert_eq!(battlefield.team_with(1), TeamId::Soldiers);
    Ok(())
}

#[test]
fn the_highest_number_that_a_tile_can_have_fits() {
    // These are the limits in `terrain_grid.rs`: 2,000 by 2,000 tiles, and the levels 0 to 1,000.
    let last = Position {
        x: 1_999,
        y: 1_999,
        level: 1_000,
    };
    assert_eq!(number_of(last, (2_000, 2_000)), 4_003_999_999);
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
