//! Who may do what, and what they are told.

use std::collections::BTreeSet;

use serde_json::Value;
use xpired_engine::events::{Event, Order, TeamId};
use xpired_engine::seed::Seed;
use xpired_engine::seeded_random::{Purpose, SeededRandom};
use xpired_mediator::mediator::SimMediator;
use xpired_mediator::players::{Player, Players, person_against_bot};
use xpired_mediator::problem::ProblemKind;

use crate::Tested;
use crate::engine_helpers::{alien, at, field, setup, soldier};
use crate::folder::Folder;
use crate::helpers::{
    ALIENS, BREAK_THE_HUT, SOLDIERS, doomed_hut, kind_of, mediator, play_on, read_save,
};

/// The aliens that a person who has the soldiers sees, from what they were told.
#[derive(Default)]
struct InView(BTreeSet<u32>);

impl InView {
    /// Take in an event, and say what it gives away.
    fn check(&mut self, event: &Event, aliens: &BTreeSet<u32>) -> Result<(), String> {
        let json = serde_json::to_value(event).unwrap_or_default();
        let number = |name: &str| {
            let id = json.get(name).and_then(Value::as_u64)?;
            u32::try_from(id).ok()
        };
        let is_mine = json.get("side").is_none_or(|side| side == "soldiers");
        if let Event::EnemySighted { unit, .. } = event {
            self.0.insert(unit.id);
        } else if let Event::BattleStarted(_) = event {
            return Err("The setup has aliens and the seed.".to_owned());
        } else if let Event::TeamBriefed(briefing) = event {
            if briefing.units.iter().any(|unit| unit.team == ALIENS) {
                return Err("The briefing has aliens.".to_owned());
            }
        } else if let Event::TurnStarted { .. } | Event::BuildingWeakened { .. } = event {
        } else if !is_mine {
            return Err(format!("This is for the aliens: {json}"));
        } else if let Event::UnitRevealed { .. } = event {
        } else {
            let mut named = ["unit", "target", "by"].into_iter().filter_map(number);
            if named.any(|id| aliens.contains(&id) && !self.0.contains(&id)) {
                return Err(format!("This names somebody out of view: {json}"));
            }
            if let Event::UnitLost { unit, .. } | Event::UnitKilled { unit, .. } = event {
                self.0.remove(unit);
            }
        }
        Ok(())
    }
}

#[test]
fn a_person_is_told_only_what_their_team_knows() -> Tested {
    let folder = Folder::new();
    let mut mediator = mediator(&folder);
    let mut sighted = 0;
    for seed in 0..10 {
        let id = mediator
            .start(Seed::from(seed), person_against_bot())?
            .battle_id;
        let save = read_save(&folder, id);
        // The save has the setup in its third line. A person never gets to see it.
        let setup: Value = serde_json::from_str(save.lines().nth(2).unwrap_or_default())?;
        let units = setup["battle_setup"]["units"].as_array();
        let aliens = units.into_iter().flatten();
        let aliens = aliens.filter(|unit| unit["side"] == "aliens");
        let aliens = aliens.filter_map(|unit| u32::try_from(unit["id"].as_u64()?).ok());
        let aliens: BTreeSet<u32> = aliens.collect();
        assert_eq!(aliens.len(), 5);

        let mut view = InView::default();
        for update in play_on(
            &mut mediator,
            &mut SeededRandom::new(Seed::from(seed), Purpose::Map),
            id,
            60,
        )? {
            for event in &update.events {
                view.check(event, &aliens)
                    .map_err(|leak| format!("Seed {seed}: {leak}"))?;
            }
            for choice in &update.choices {
                assert!(!aliens.contains(&choice.unit));
                assert!(
                    choice
                        .shots
                        .iter()
                        .all(|shot| view.0.contains(&shot.target))
                );
            }
            sighted += view.0.len();
        }
    }
    assert!(sighted > 50, "{sighted}");
    Ok(())
}

#[test]
fn only_the_team_that_moves_gives_orders_and_has_choices() -> Tested {
    let folder = Folder::new();
    let mut mediator = mediator(&folder);
    let people = [(SOLDIERS, Player::Person), (ALIENS, Player::Person)];
    let id = mediator.start_from(doomed_hut(), people.into())?.battle_id;
    let end = |mediator: &mut SimMediator, team| mediator.order(id, team, Order::EndTurn {});
    let refused = Some(ProblemKind::Refused);
    assert_eq!(mediator.update(id, ALIENS, 0)?.choices, []);
    assert_eq!(mediator.update(id, SOLDIERS, 0)?.choices.len(), 1);
    assert_eq!(kind_of(end(&mut mediator, ALIENS)), refused);
    assert_eq!(kind_of(mediator.preview(id, ALIENS, 2, at(3, 4))), refused);
    // This throw is possible, but only for the soldiers, and the answer would say what they know.
    assert_eq!(kind_of(mediator.preview(id, ALIENS, 1, at(3, 4))), refused);
    // The answer says nothing about what the aliens can do now.
    assert_eq!(end(&mut mediator, SOLDIERS)?.choices, []);
    assert_eq!(kind_of(end(&mut mediator, SOLDIERS)), refused);
    let known = mediator.update(id, ALIENS, 0)?.known;
    let update = end(&mut mediator, ALIENS)?;
    assert_eq!(update.known, known + update.events.len());
    assert_eq!(mediator.update(id, ALIENS, known)?.events, update.events);
    assert_eq!(mediator.update(id, ALIENS, 10_000)?.events, []);
    Ok(())
}

#[test]
fn a_battle_that_is_over_stays_open_and_says_that_it_is_over() -> Tested {
    let folder = Folder::new();
    let mut mediator = mediator(&folder);
    let units = vec![soldier(1, at(2, 5)), alien(2, at(9, 5))];
    let mut short = setup(field(12, 12, Vec::new()), units);
    short.max_turns = 1;
    let people = [(SOLDIERS, Player::Person), (ALIENS, Player::Person)];
    let id = mediator.start_from(short, people.into())?.battle_id;
    mediator.order(id, SOLDIERS, Order::EndTurn {})?;
    // It ends in the turn of the aliens, and they stay the team that moves.
    assert!(mediator.order(id, ALIENS, Order::EndTurn {})?.is_over);
    let over = Some((ProblemKind::Refused, "The battle is over.".to_owned()));
    for team in [SOLDIERS, ALIENS] {
        let order = mediator.order(id, team, Order::EndTurn {}).err();
        assert_eq!(order.map(|why| (why.kind, why.message)), over);
        let preview = mediator.preview(id, team, 1, at(4, 5)).err();
        assert_eq!(preview.map(|why| (why.kind, why.message)), over);
        let update = mediator.update(id, team, 0)?;
        assert!(update.is_over);
        assert_eq!(update.choices, []);
        assert!(matches!(
            update.events.last(),
            Some(Event::BattleEnded { .. })
        ));
    }
    mediator.close(id)?;
    Ok(())
}

#[test]
fn nobody_can_ask_for_what_a_bot_knows() -> Tested {
    let folder = Folder::new();
    let mut mediator = mediator(&folder);
    let id = mediator
        .start_from(doomed_hut(), person_against_bot())?
        .battle_id;
    let mistake = Some(ProblemKind::Mistake);
    assert_eq!(kind_of(mediator.update(id, ALIENS, 0)), mistake);
    let order = mediator.order(id, ALIENS, Order::EndTurn {});
    assert_eq!(kind_of(order), mistake);
    assert_eq!(kind_of(mediator.preview(id, ALIENS, 2, at(3, 4))), mistake);
    let blast = mediator.preview(id, SOLDIERS, 1, at(3, 4))?;
    // The one on the roof is too high up.
    assert_eq!(blast.units, [0_u32; 0]);
    assert!(blast.tiles.contains(&at(3, 4)));
    mediator.close(id)?;
    let update = mediator.update(id, SOLDIERS, 0);
    assert_eq!(kind_of(update), Some(ProblemKind::NotOpen));

    // Unit 1 sees one tile far. The alien is two tiles away, where the grenade would hurt it too.
    let mut dark = setup(
        field(8, 8, Vec::new()),
        vec![soldier(1, at(0, 4)), alien(2, at(2, 4))],
    );
    for unit in &mut dark.units {
        unit.sight = 1;
    }
    let id = mediator.start_from(dark, person_against_bot())?.battle_id;
    let blast = mediator.preview(id, SOLDIERS, 1, at(1, 4))?;
    assert!(blast.tiles.contains(&at(2, 4)));
    assert_eq!(blast.units, [1]);
    Ok(())
}

#[test]
fn every_team_needs_a_player_and_every_setup_has_to_make_sense() -> Tested {
    let folder = Folder::new();
    let mut mediator = mediator(&folder);
    let mistake = Some(ProblemKind::Mistake);
    let incomplete = [
        Players::new(),
        [(SOLDIERS, Player::Person)].into(),
        [(ALIENS, Player::HunterBot)].into(),
    ];
    for players in incomplete.clone() {
        assert_eq!(kind_of(mediator.start(Seed::from(1), players)), mistake);
    }
    let mut crowded = doomed_hut();
    crowded.units.push(soldier(9, at(0, 4)));
    let crowded = mediator.start_from(crowded, person_against_bot());
    assert_eq!(kind_of(crowded), mistake);
    assert_eq!(mediator.saves()?, []);
    // A battle that is saved already needs them just as much.
    let id = mediator
        .start_from(doomed_hut(), person_against_bot())?
        .battle_id;
    for players in incomplete {
        assert_eq!(kind_of(mediator.load(id, players.clone(), None)), mistake);
        assert_eq!(kind_of(mediator.start_again(id, players)), mistake);
    }
    assert_eq!(mediator.saves()?.len(), 1);
    Ok(())
}

#[test]
fn a_refused_order_changes_nothing() -> Tested {
    let folder = Folder::new();
    let mut mediator = mediator(&folder);
    let id = mediator
        .start_from(doomed_hut(), person_against_bot())?
        .battle_id;
    let (save, before) = (read_save(&folder, id), mediator.update(id, SOLDIERS, 0)?);
    let problem = mediator
        .order(id, SOLDIERS, Order::Reload { unit: 1 })
        .err();
    let problem = problem.ok_or("The weapon is loaded.")?;
    assert_eq!(problem.kind, ProblemKind::Refused);
    assert_eq!(problem.message, "Unit 1 is already loaded.");
    assert_eq!(mediator.update(id, SOLDIERS, 0)?, before);
    assert_eq!(read_save(&folder, id), save);
    // The dice have not changed either. The save does not have the refused order, so if that had
    // used up a roll, the shots of the bot would come out differently when the save is played again.
    mediator.order(id, SOLDIERS, BREAK_THE_HUT)?;
    let events = mediator.order(id, SOLDIERS, Order::EndTurn {})?.events;
    let is_shot = |event: &Event| matches!(event, Event::ShotFired { .. });
    assert!(events.iter().any(is_shot), "Nobody rolled any dice.");
    mediator.check(id)?;
    Ok(())
}

#[test]
fn a_refusal_does_not_say_who_is_out_there() -> Tested {
    let folder = Folder::new();
    let mut mediator = mediator(&folder);
    let mut hidden = doomed_hut();
    for unit in &mut hidden.units {
        unit.sight = 1;
    }
    let id = mediator.start_from(hidden, person_against_bot())?.battle_id;
    // Units 2 and 3 are alive, and there is no unit 7. All get the same answer.
    for target in [2, 3, 7] {
        let shot = mediator.order(id, SOLDIERS, Order::Shoot { unit: 1, target });
        let message = shot.err().map(|problem| problem.message);
        let expected = "The target is not an enemy in view.";
        assert_eq!(message.as_deref(), Some(expected));
    }
    // It is the same when somebody tries to give orders to them.
    for unit in [2, 3, 7] {
        let watch = mediator.order(id, SOLDIERS, Order::Overwatch { unit });
        let message = watch.err().map(|problem| problem.message);
        assert_eq!(
            message,
            Some(format!("Unit {unit} cannot take orders now."))
        );
    }
    Ok(())
}

#[test]
fn what_a_team_has_learned_is_the_same_as_in_an_update() -> Tested {
    let folder = Folder::new();
    let mut mediator = mediator(&folder);
    let opened = mediator.start_from(doomed_hut(), person_against_bot())?;
    let id = opened.battle_id;
    mediator.order(id, SOLDIERS, Order::EndTurn {})?;
    let learned = mediator.learned(id, SOLDIERS)?.to_vec();
    assert_eq!(learned, mediator.update(id, SOLDIERS, 0)?.events);
    let of_a_bot = mediator.learned(id, ALIENS).map(<[Event]>::len);
    assert_eq!(kind_of(of_a_bot), Some(ProblemKind::Mistake));
    mediator.close(id)?;
    let closed = mediator.learned(id, SOLDIERS).map(<[Event]>::len);
    assert_eq!(kind_of(closed), Some(ProblemKind::NotOpen));
    Ok(())
}

/// What she gives out has to work for a program in C++, which gets it as JSON.
#[test]
fn answers_can_be_written_as_json() -> Tested {
    let folder = Folder::new();
    let mut mediator = mediator(&folder);
    let opened = mediator.start_from(doomed_hut(), person_against_bot())?;
    let id = opened.battle_id;
    let update = serde_json::to_value(mediator.update(id, SOLDIERS, 0)?)?;
    assert_eq!(update["battle_id"], id.to_string());
    assert_eq!(update["events"][0]["type"], "team_briefed");
    let blast = serde_json::to_value(mediator.preview(id, SOLDIERS, 1, at(3, 4))?)?;
    assert!(blast["tiles"].is_array() && blast["units"].is_array());
    assert_eq!(serde_json::to_value(&opened)?["is_over"], false);
    assert_eq!(serde_json::to_value(mediator.check(id)?)?["log"], "yes");
    assert!(serde_json::to_value(mediator.saves()?)?[0]["problem"].is_null());
    let problem = mediator.update(id, TeamId::Aliens, 0).err();
    assert_eq!(serde_json::to_value(problem)?["kind"], "mistake");
    Ok(())
}
