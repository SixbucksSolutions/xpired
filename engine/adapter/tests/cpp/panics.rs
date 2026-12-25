//! What happens after a panic that only the Adapter catches. Rust ends the whole program when a panic gets as
//! far as C++, so each of these tests also shows that the program goes on.

use std::fs;

use serde_json::{Value, json};
use uuid::Uuid;
use xpired_mediator::log::Entry;
use xpired_mediator::mediator::SimMediator;

use crate::Tested;
use crate::folder::Folder;
use crate::game::{finished, for_tests};

fn overwatch(id: &Value, unit: u32) -> Value {
    let order = json!({"type": "overwatch", "unit": unit});
    json!({"order": {"battle_id": id, "team": "soldiers", "order": order}})
}

/// The panic comes when the battle has gone on since its last save. That stands for any battle that is half
/// changed: nobody may play on with it, and it MUST NOT get into the save.
#[test]
fn after_a_panic_the_last_good_save_can_be_loaded() -> Tested {
    let folder = Folder::new();
    for_tests()?.play(&folder, |game| {
        let players = json!({"soldiers": "person", "aliens": "hunter_bot"});
        let start = json!({"start_random": {"players": players}});
        let id = game.answer(&start)?["battle_id"].clone();
        let update = json!({"update": {"battle_id": id, "team": "soldiers", "known": 0}});
        let load = json!({"load": {"battle_id": id, "players": players}});
        let battle: Uuid = serde_json::from_value(id.clone())?;
        game.answer(&overwatch(&id, 1))?;
        let good = fs::read(folder.file(battle, "save.jsonl"))?;
        let before = game.answer(&update)?;

        // She writes a save to `save.tmp` first. A folder with that name makes it fail.
        fs::create_dir_all(folder.file(battle, "save.tmp"))?;
        let not_saved = game.answer(&overwatch(&id, 2))?;
        assert_ne!(not_saved["notices"], json!([]), "It could not be saved.");
        fs::remove_dir(folder.file(battle, "save.tmp"))?;

        let problem = game.problem(&json!({"panic_for_tests": {}}))?;
        assert_eq!(problem["kind"], "crash");
        let message = problem["message"].as_str().unwrap_or_default();
        assert!(message.contains("What was saved is safe"), "{message}");
        // Whoever has to find the mistake gets the text, the file with the line, and the way there.
        let detail = problem["detail"].as_str().unwrap_or_default();
        for part in ["This is on purpose.\n", "requests.rs:", "xpired_ask"] {
            assert!(detail.contains(part), "{part}: {detail}");
        }
        assert!(!message.contains("This is on purpose."), "{message}");

        for request in [
            &update,
            &overwatch(&id, 3),
            &json!({"close": {"battle_id": id}}),
        ] {
            assert_eq!(game.problem(request)?["kind"], "not_open", "{request}");
        }
        assert_eq!(fs::read(folder.file(battle, "save.jsonl"))?, good);

        // The battle is as it was in the save, and goes on from there.
        game.answer(&load)?;
        assert_eq!(game.answer(&update)?, before);
        game.answer(&overwatch(&id, 2))?;
        game.answer(&json!({"close": {"battle_id": id}}))?;
        Ok(())
    })?;
    let mediator = SimMediator::new(folder.path(), "Test");
    let saves = mediator.saves()?;
    let [save] = saves.as_slice() else {
        return Err(format!("{saves:?}").into());
    };
    assert_eq!(mediator.check(save.battle_id)?.orders, 2);

    // The battle was opened before the panic, and again after it by a new `SimMediator`. The log says for both
    // which build of the game it was.
    let log = fs::read_to_string(folder.file(save.battle_id, "log.jsonl"))?;
    let entries: Vec<Entry> = log
        .lines()
        .map(serde_json::from_str)
        .collect::<Result<_, _>>()?;
    let builds = entries.iter().filter_map(|entry| {
        if let Entry::Opened { build, .. } = entry {
            Some(build.as_str())
        } else {
            None
        }
    });
    assert_eq!(builds.collect::<Vec<_>>(), ["game.cpp 0.1.0"; 2]);
    Ok(())
}

/// Three threads each let bots play 5 battles, and a fourth one panics 5 times in between.
#[test]
fn threads_wait_for_each_other_also_after_a_panic() -> Tested {
    let folder = Folder::new();
    let done = for_tests()?.command("threads", &folder)?.output()?;
    let errors = String::from_utf8_lossy(&done.stderr);
    assert!(done.status.success(), "{errors}");
    let output = String::from_utf8(done.stdout)?;
    let replies = output.lines().map(serde_json::from_str);
    let replies: Vec<Value> = replies.collect::<Result<_, _>>()?;
    let (battles, crashes) = replies.split_at_checked(15).ok_or("Too few answers.")?;
    assert_eq!(crashes.len(), 5);
    for crash in crashes {
        assert_eq!(crash["problem"]["kind"], "crash", "{crash}");
    }
    let mediator = SimMediator::new(folder.path(), "Test");
    for battle in battles {
        assert_eq!(battle["answer"]["is_over"], true, "{battle}");
        let id = serde_json::from_value(battle["answer"]["battle_id"].clone())?;
        // Two threads in one battle would have left a mess here.
        assert!(mediator.check(id)?.label.is_over);
    }
    assert_eq!(mediator.saves()?.len(), battles.len());
    Ok(())
}

#[test]
fn a_game_does_not_get_the_request_that_panics() -> Tested {
    finished()?.play(&Folder::new(), |game| {
        let problem = game.problem(&json!({"panic_for_tests": {}}))?;
        assert_eq!(problem["kind"], "mistake");
        Ok(())
    })
}
