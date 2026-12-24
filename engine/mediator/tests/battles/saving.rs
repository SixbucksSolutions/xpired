//! What is saved comes back as it was.

use xpired_engine::battle::Battle;
use xpired_engine::bots;
use xpired_engine::events::{EndReason, Event, Order};
use xpired_engine::scenario::new_battle;
use xpired_engine::seed::Seed;
use xpired_engine::seeded_random::{Purpose, SeededRandom};
use xpired_mediator::log::Belonging;
use xpired_mediator::players::{Player, only_bots, person_against_bot};
use xpired_mediator::problem::ProblemKind;

use crate::Tested;
use crate::engine_helpers::{alien, at, field, setup, soldier};
use crate::folder::Folder;
use crate::helpers::{
    ALIENS, BREAK_THE_HUT, SOLDIERS, doomed_hut, events_of, kind_of, mediator, play_on, read_save,
};

/// Leave out when it was saved, and the checksum that covers that too.
fn without_time(save: &str) -> Vec<&str> {
    let lines = save.lines();
    lines
        .filter(|line| !line.starts_with("{\"label\"") && !line.starts_with("{\"file_checksum\""))
        .collect()
}

#[test]
fn a_battle_goes_on_after_loading_as_if_nothing_had_happened() -> Tested {
    let folder = Folder::new();
    for seed in 0..12 {
        let mut first = mediator(&folder);
        let id = first
            .start(Seed::from(seed), person_against_bot())?
            .battle_id;
        let mut dice = SeededRandom::new(Seed::from(seed), Purpose::Map);
        let played = play_on(&mut first, &mut dice, id, 12)?;
        let mut second = mediator(&folder);
        assert_eq!(second.load(id, person_against_bot(), None)?.battle_id, id);
        let known = second.update(id, SOLDIERS, 0)?;
        assert_eq!(known, first.update(id, SOLDIERS, 0)?);
        assert_eq!(known.events, events_of(&played));

        // Both play the same orders from here on, and the save has all of them in the end.
        let mut same_dice = dice.clone();
        let rest = play_on(&mut first, &mut dice, id, 200)?;
        let save = read_save(&folder, id);
        assert_eq!(play_on(&mut second, &mut same_dice, id, 200)?, rest);
        assert_eq!(without_time(&read_save(&folder, id)), without_time(&save));
        second.check(id)?;
    }
    Ok(())
}

#[test]
fn bots_play_the_battle_that_the_sim_engine_plays_alone() -> Tested {
    let folder = Folder::new();
    let mut mediator = mediator(&folder);
    for seed in 0..16 {
        let opened = mediator.start(Seed::from(seed), only_bots())?;
        assert!(opened.is_over);
        let (mut battle, _) = Battle::new(new_battle(Seed::from(seed))?)?;
        let steps = bots::play(&mut battle)?;
        let last = steps.last().and_then(|(outcome, _)| outcome.events.last());
        let Some(&Event::BattleEnded { winner, turn, .. }) = last else {
            return Err("The battle has no end.".into());
        };
        let save = mediator.check(opened.battle_id)?;
        assert_eq!(save.orders, battle.orders().len());
        assert_eq!(save.log, Belonging::Yes);
        let label = (save.label.is_over, save.label.winner, save.label.turn);
        assert_eq!(label, (true, winner, turn));
    }
    Ok(())
}

#[test]
fn a_battle_in_which_a_building_falls_comes_back() -> Tested {
    let folder = Folder::new();
    let mut first = mediator(&folder);
    let people = [(SOLDIERS, Player::Person), (ALIENS, Player::Person)];
    let id = first.start_from(doomed_hut(), people.into())?.battle_id;
    first.order(id, SOLDIERS, BREAK_THE_HUT)?;
    let weakened = first.update(id, SOLDIERS, 0)?;
    let mut second = mediator(&folder);
    second.load(id, people.into(), None)?;
    assert_eq!(second.update(id, SOLDIERS, 0)?, weakened);
    second.order(id, SOLDIERS, Order::EndTurn {})?;
    let end = second.order(id, ALIENS, Order::EndTurn {})?;
    let has_fallen = |event: &Event| matches!(event, Event::BuildingCollapsed { .. });
    assert!(end.events.iter().any(has_fallen));

    let mut third = mediator(&folder);
    third.load(id, people.into(), None)?;
    for team in [SOLDIERS, ALIENS] {
        assert_eq!(third.update(id, team, 0)?, second.update(id, team, 0)?);
    }
    Ok(())
}

#[test]
fn a_battle_that_runs_out_of_turns_comes_back() -> Tested {
    let folder = Folder::new();
    let mut mediator = mediator(&folder);
    // Nobody sees far enough to find the others.
    let mut units = vec![soldier(1, at(0, 0)), alien(2, at(9, 0))];
    for unit in &mut units {
        unit.sight = 1;
    }
    let mut short = setup(field(10, 1, vec![]), units);
    short.max_turns = 3;
    let people = [(SOLDIERS, Player::Person), (ALIENS, Player::Person)];
    let id = mediator.start_from(short, people.into())?.battle_id;
    for team in [SOLDIERS, ALIENS, SOLDIERS, ALIENS, SOLDIERS] {
        assert!(!mediator.order(id, team, Order::EndTurn {})?.is_over);
    }
    let end = mediator.order(id, ALIENS, Order::EndTurn {})?;
    let limit = Event::BattleEnded {
        winner: None,
        reason: EndReason::TurnLimit,
        turn: 3,
    };
    assert_eq!(end.events.last(), Some(&limit));
    assert!(mediator.load(id, people.into(), None)?.is_over);
    let label = mediator.check(id)?.label;
    assert_eq!((label.is_over, label.winner, label.turn), (true, None, 3));
    let refused = mediator.order(id, SOLDIERS, Order::EndTurn {});
    assert_eq!(kind_of(refused), Some(ProblemKind::Refused));
    Ok(())
}

#[test]
fn going_back_plays_on_from_an_earlier_order_of_the_same_battle() -> Tested {
    let folder = Folder::new();
    let mut mediator = mediator(&folder);
    // Everybody is far apart, so nothing depends on the dice.
    let soldiers = [
        soldier(1, at(0, 1)),
        soldier(2, at(0, 3)),
        soldier(3, at(0, 5)),
    ];
    let units = [&soldiers[..], &[alien(4, at(29, 29))]].concat();
    let start = setup(field(30, 30, Vec::new()), units);
    let id = mediator.start_from(start, person_against_bot())?.battle_id;
    let mut updates = vec![mediator.update(id, SOLDIERS, 0)?];
    for order in [
        Order::Overwatch { unit: 1 },
        Order::Overwatch { unit: 2 },
        Order::Overwatch { unit: 3 },
        Order::EndTurn {},
    ] {
        updates.push(mediator.order(id, SOLDIERS, order)?);
    }
    let after_two = events_of(updates.get(..3).unwrap_or_default());
    let save = read_save(&folder, id);
    let orders = mediator.check(id)?.orders;

    let back = mediator.load(id, person_against_bot(), Some(2))?;
    assert_eq!(back.battle_id, id);
    assert_eq!(mediator.update(id, SOLDIERS, 0)?.events, after_two);
    // Whoever only looks loses nothing.
    assert_eq!(read_save(&folder, id), save);
    let too_many = mediator.load(id, person_against_bot(), Some(orders + 1));
    assert_eq!(kind_of(too_many), Some(ProblemKind::Missing));
    // The battle that was open still is.
    let path = vec![at(1, 5)];
    mediator.order(id, SOLDIERS, Order::Move { unit: 3, path })?;
    assert_eq!(mediator.check(id)?.orders, 3);
    assert_eq!(mediator.saves()?.len(), 1);
    Ok(())
}

#[test]
fn bots_finish_a_battle_that_goes_back() -> Tested {
    let folder = Folder::new();
    let mut mediator = mediator(&folder);
    let id = mediator.start(Seed::from(3), only_bots())?.battle_id;
    let save = read_save(&folder, id);
    let last = mediator.check(id)?.orders;
    for orders in [0, last / 4, last / 2] {
        assert!(mediator.load(id, only_bots(), Some(orders))?.is_over);
        // They decide the same again.
        assert_eq!(without_time(&read_save(&folder, id)), without_time(&save));
        assert_eq!(mediator.check(id)?.log, Belonging::Yes);
    }
    // A battle that a person began is saved at its new end, because nobody gives an order now.
    let begun = mediator
        .start(Seed::from(3), person_against_bot())?
        .battle_id;
    assert!(!mediator.check(begun)?.label.is_over);
    assert!(mediator.load(begun, only_bots(), None)?.is_over);
    assert!(mediator.check(begun)?.label.is_over);
    Ok(())
}
