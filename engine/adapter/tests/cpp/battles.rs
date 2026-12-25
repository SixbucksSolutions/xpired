//! A whole battle through the Adapter, compared with the `SimMediator` herself.

use std::error::Error;
use std::fs;

use serde_json::{Value, json};
use uuid::Uuid;
use xpired_engine::events::{Order, TeamId};
use xpired_engine::seed::Seed;
use xpired_mediator::log::Entry;
use xpired_mediator::mediator::SimMediator;
use xpired_mediator::players::{Player, Players, only_bots};

use crate::Tested;
use crate::folder::Folder;
use crate::game::finished;

fn two_people() -> Players {
    [TeamId::Soldiers, TeamId::Aliens]
        .map(|team| (team, Player::Person))
        .into()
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
    finished()?.play(&folder, |game| {
        let players = two_people();
        let load = json!({"load": {"battle_id": id, "players": players, "orders": 0}});
        assert_eq!(game.answer(&load)?["is_over"], false);
        for (team, order) in &orders {
            let request = json!({"order": {"battle_id": id, "team": team, "order": order}});
            answers.push(game.send(request.to_string().as_bytes())?);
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
        assert_eq!(
            answer,
            &format!(r#"{{"answer":{}}}"#, serde_json::to_string(&update)?)
        );
    }

    // The save shows that the seed would be found.
    let save = fs::read_to_string(folder.file(id, "save.jsonl"))?;
    assert!(save.contains(&seed.to_string()), "The save has the seed.");
    let told = answers.concat();
    assert!(!told.contains(&seed.to_string()), "No answer has the seed.");
    Ok(())
}
