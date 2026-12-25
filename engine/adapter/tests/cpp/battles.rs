//! A whole battle through the Adapter, compared with the `SimMediator` herself.

use std::error::Error;
use std::fs;

use serde::Serialize;
use serde_json::{Value, json};
use uuid::Uuid;
use xpired_engine::events::{Order, TeamId};
use xpired_engine::map_data::{NORTH_EDGE, Position};
use xpired_engine::seed::Seed;
use xpired_mediator::log::Entry;
use xpired_mediator::mediator::{Opened, SimMediator};
use xpired_mediator::players::{Player, Players, only_bots, person_against_bot};

use xpired_scene::showing::{changes_since, scene_after};

use crate::Tested;
use crate::engine_helpers::{a_crate, alien, at, door, edge, field, hut, setup, soldier};
use crate::folder::Folder;
use crate::game::finished;

fn two_people() -> Players {
    [TeamId::Soldiers, TeamId::Aliens]
        .map(|team| (team, Player::Person))
        .into()
}

/// Make a battle of one soldier against one alien who see each other, and close it again. The soldier is next.
pub(crate) fn small_battle(folder: &Folder) -> Result<Uuid, Box<dyn Error>> {
    let units = vec![soldier(1, at(0, 0)), alien(2, at(7, 0))];
    let mut mediator = SimMediator::new(folder.path(), "Test");
    let opened = mediator.start_from(setup(field(8, 1, vec![]), units), person_against_bot());
    Ok(opened?.battle_id)
}

/// Make a battle in which there is one of everything that can be drawn, and close it again. The soldiers have
/// given two orders. Somebody saw unit 10 in the hut and went away, and the hut is about to fall.
pub(crate) fn battle_with_everything(folder: &Folder) -> Result<Uuid, Box<dyn Error>> {
    let mut map = hut(12);
    let crate_and_door = [
        a_crate(8, at(8, 8), 4),
        door(9, edge(9, 9, NORTH_EDGE), false),
    ];
    map.obstacles.extend(crate_and_door);
    let mut units = vec![soldier(1, at(0, 4)), soldier(3, at(5, 11))];
    units.extend([alien(10, at(5, 5)), alien(11, at(11, 0))]);
    for (unit, sight) in units.iter_mut().zip([3, 6]) {
        unit.sight = sight;
    }
    let mut mediator = SimMediator::new(folder.path(), "Test");
    let opened = mediator.start_from(setup(map, units), person_against_bot());
    let id = opened?.battle_id;
    let path = vec![at(6, 11), at(7, 11), at(8, 11)];
    for order in [
        Order::Move { unit: 3, path },
        Order::ThrowGrenade {
            unit: 1,
            at: at(3, 4),
        },
    ] {
        mediator.order(id, TeamId::Soldiers, order)?;
    }
    Ok(id)
}

/// Let bots play battles until somebody wins one. The rules may change, and with them who wins a battle.
/// So this does not know which seed it will be.
fn won_battle(folder: &Folder) -> Result<(Seed, Uuid), Box<dyn Error>> {
    let mut mediator = SimMediator::new(folder.path(), "Test");
    for byte in 1..=u8::MAX {
        let seed = Seed::from([byte; 32]);
        let id = mediator.start(seed, only_bots())?.battle_id;
        if mediator.check(id)?.label.winner.is_some() {
            return Ok((seed, id));
        }
    }
    Err("Nobody ever wins.".into())
}

/// Return every order of both teams. The log has them, and says which team gave each.
fn orders_of(folder: &Folder, id: Uuid) -> Result<Vec<(TeamId, Order)>, Box<dyn Error>> {
    let log = fs::read_to_string(folder.file(id, "log.jsonl"))?;
    let entries: Vec<Entry> = log
        .lines()
        .map(serde_json::from_str)
        .collect::<Result<_, _>>()?;
    let orders = entries.into_iter().filter_map(|entry| {
        if let Entry::Order { team, order, .. } = entry {
            Some((team, order))
        } else {
            None
        }
    });
    Ok(orders.collect())
}

/// Bots play a battle first, only to have good orders. Then two people give the same ones again: in the
/// program in C++, and here without the Adapter. Every answer has to be the same, letter for letter.
///
/// No file with a battle is in this repository for this. Its answers would be old after every change to the
/// rules, and this is not about the rules.
#[test]
fn a_battle_in_cpp_is_the_same_as_one_in_rust() -> Tested {
    let folder = Folder::new();
    let (seed, id) = won_battle(&folder)?;
    let orders = orders_of(&folder, id)?;
    let mut answers = Vec::new();
    let mut drawn = Vec::new();
    finished()?.play(&folder, |game| {
        let players = two_people();
        let load = json!({"load": {"battle_id": id, "players": players, "orders": 0}});
        assert_eq!(game.answer(&load)?["is_over"], false);
        for (team, order) in &orders {
            let request = json!({"order": {"battle_id": id, "team": team, "order": order}});
            answers.push(game.send(request.to_string().as_bytes())?);
        }
        for team in [TeamId::Soldiers, TeamId::Aliens] {
            let about = json!({"battle_id": id, "team": team, "known": 40});
            for name in ["scene", "changes"] {
                drawn.push(game.send(json!({ name: about }).to_string().as_bytes())?);
            }
        }
        Ok(())
    })?;

    let last: Value = serde_json::from_str(answers.last().ok_or("There was no order.")?)?;
    assert_eq!(last["answer"]["is_over"], true);
    let end = last["answer"]["events"]
        .as_array()
        .and_then(|events| events.last());
    let end = end.ok_or("Nothing happened at the end.")?;
    assert_eq!(end["type"], "battle_ended");
    assert_ne!(end["winner"], Value::Null, "Somebody wins.");

    let mut mediator = SimMediator::new(folder.path(), "Test");
    // What the program in C++ has saved is a whole battle too.
    assert_eq!(mediator.check(id)?.orders, orders.len());
    mediator.load(id, two_people(), Some(0))?;
    assert_eq!(answers.len(), orders.len());
    for (answer, (team, order)) in answers.iter().zip(orders) {
        let update = mediator.order(id, team, order)?;
        assert_eq!(answer, &text_of(&update)?);
    }
    for (texts, team) in drawn.chunks(2).zip([TeamId::Soldiers, TeamId::Aliens]) {
        let learned = mediator.update(id, team, 0)?.events;
        let (scene, turn) = scene_after(learned.get(..40).ok_or("It was short.")?);
        let changes = changes_since(&learned, 40);
        let expected = [
            json!({"answer": {"turn": turn, "scene": scene, "notices": []}}),
            json!({"answer": {"changes": changes, "notices": []}}),
        ];
        let texts = texts.iter().map(|text| serde_json::from_str(text));
        let texts: Vec<Value> = texts.collect::<Result<_, _>>()?;
        assert_eq!(texts, expected, "{team:?}");
    }

    // The save shows that the seed would be found.
    let save = fs::read_to_string(folder.file(id, "save.jsonl"))?;
    assert!(save.contains(&seed.to_string()), "The save has the seed.");
    let told = [answers, drawn].concat().concat();
    assert!(!told.contains(&seed.to_string()), "No answer has the seed.");
    Ok(())
}

/// The same text that the Adapter has to return for this answer of the `SimMediator`.
fn text_of<Answer>(answer: &Answer) -> Result<String, Box<dyn Error>>
where
    Answer: Serialize,
{
    Ok(format!(
        r#"{{"answer":{}}}"#,
        serde_json::to_string(answer)?
    ))
}

/// Every field of a request changes something here. So one that the Adapter mixes up or forgets is noticed.
#[test]
fn every_field_of_a_request_gets_to_her() -> Tested {
    let folder = Folder::new();
    let id = small_battle(&folder)?;
    let mut mediator = SimMediator::new(folder.path(), "Test");
    let (team, at) = (TeamId::Aliens, at(2, 0));
    let order = Order::EndTurn {};
    mediator.load(id, two_people(), None)?;
    mediator.order(id, TeamId::Soldiers, order)?;
    let update = mediator.update(id, team, 3)?;
    assert!(
        (1..update.known).contains(&update.events.len()),
        "{update:?}"
    );
    let blast = mediator.preview(id, team, 2, at)?;
    let (saves, check) = (mediator.saves()?, mediator.check(id)?);

    finished()?.play(&folder, |game| {
        let mut same = |request: &Value, expected: String| -> Tested {
            let answer = game.send(request.to_string().as_bytes())?;
            assert_eq!(answer, expected, "{request}");
            Ok(())
        };
        same(&json!({"saves": {}}), text_of(&saves)?)?;
        same(&json!({"check": {"battle_id": id}}), text_of(&check)?)?;
        let load = json!({"battle_id": id, "players": two_people()});
        let opened = Opened {
            battle_id: id,
            is_over: false,
            notices: Vec::new(),
        };
        same(&json!({ "load": load }), text_of(&opened)?)?;
        let known = json!({"battle_id": id, "team": team, "known": 3});
        same(&json!({ "update": known }), text_of(&update)?)?;
        let throw = json!({"battle_id": id, "team": team, "unit": 2, "at": at});
        same(&json!({ "preview": throw }), text_of(&blast)?)?;
        // The soldier at (0, 0) is unit 1, and the alien who throws is unit 2.
        let click = |on: Value, throwing: bool| {
            let click =
                json!({"battle_id": id, "team": team, "unit": 2, "on": on, "throwing": throwing});
            json!({ "click": click })
        };
        let order = |order: Option<Order>| {
            let order = serde_json::to_string(&order).unwrap_or_default();
            format!(r#"{{"answer":{{"order":{order},"notices":[]}}}}"#)
        };
        let shoot = Some(Order::Shoot { unit: 2, target: 1 });
        same(&click(json!({"unit": 1}), false), order(shoot))?;
        let throw = Some(Order::ThrowGrenade { unit: 2, at });
        same(&click(json!({"tile": at}), true), order(throw))?;
        let path = vec![Position { x: 6, ..at }];
        let walk = Some(Order::Move { unit: 2, path });
        same(&click(json!({"tile": [6, 0, 0]}), false), order(walk))?;
        same(&click(json!({"obstacle": 1}), false), order(None))?;

        // With bots only, the new battle is over at once, and the save stays as it is.
        let again = json!({"battle_id": id, "players": only_bots()});
        let again = game.answer(&json!({ "start_again": again }))?;
        assert_eq!(again["is_over"], true);
        assert_ne!(again["battle_id"], json!(id));
        Ok(())
    })?;
    assert_eq!(mediator.saves()?.len(), 2);
    Ok(())
}
