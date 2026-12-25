//! A notice, such as that the disk is full, comes only once. So whatever asks for one has to pass it on.

use std::fs;

use serde_json::{Value, json};
use uuid::Uuid;

use crate::Tested;
use crate::battles::small_battle;
use crate::folder::Folder;
use crate::game::{Game, finished};

const PLAYERS: [(&str, &str); 2] = [("soldiers", "person"), ("aliens", "hunter_bot")];

/// Fill the log until nothing more fits. She writes down every order, also one that the rules do not allow. The
/// answer to that one is a problem, which has no notices. So the notice about the log is still waiting.
fn fill_log(game: &mut Game, folder: &Folder, id: Uuid) -> Tested {
    let players: Value = PLAYERS.into_iter().collect();
    let opened = game.answer(&json!({"load": {"battle_id": id, "players": players}}))?;
    assert_eq!(opened["notices"], json!([]), "The log is fine.");
    let order = json!({"type": "overwatch", "unit": 2});
    let order = json!({"order": {"battle_id": id, "team": "soldiers", "order": order}});
    let mut length = 0;
    loop {
        assert_eq!(game.problem(&order)?["kind"], "refused", "{order}");
        let now = fs::metadata(folder.file(id, "log.jsonl"))?.len();
        if now == length {
            return Ok(());
        }
        length = now;
    }
}

/// Play with a notice that waits. `refused` are requests that are a problem, and `asked` is the first one after
/// them that works. It has to have the notice, and the next one none.
fn the_notice_comes_once(refused: &[Value], asked: &Value) -> Tested {
    let folder = Folder::new();
    let id = small_battle(&folder)?;
    let with_id = |request: &Value| -> Result<Value, serde_json::Error> {
        serde_json::from_str(&request.to_string().replace("ID", &id.to_string()))
    };
    finished()?.play_with_small_files(&folder, |game| {
        fill_log(game, &folder, id)?;
        for request in refused {
            assert_eq!(
                game.problem(&with_id(request)?)?["kind"],
                "mistake",
                "{request}"
            );
        }
        let first = game.answer(&with_id(asked)?)?;
        let notices = first["notices"].as_array().ok_or("It has no notices.")?;
        assert_eq!(notices.len(), 1, "{asked}");
        let notice = notices[0].as_str().unwrap_or_default();
        assert!(
            notice.starts_with("The log of this battle cannot"),
            "{notice}"
        );
        let second = game.answer(&with_id(asked)?)?;
        assert_eq!(second["notices"], json!([]), "{asked}");
        Ok(())
    })
}

fn about(known: u64) -> Value {
    json!({"battle_id": "ID", "team": "soldiers", "known": known})
}

fn click(unit: u32) -> Value {
    let on = json!({"unit": 2});
    json!({"click": {"battle_id": "ID", "team": "soldiers", "unit": unit, "on": on, "throwing": false}})
}

#[test]
fn a_scene_passes_a_notice_on() -> Tested {
    the_notice_comes_once(&[], &json!({"scene": about(1)}))
}

#[test]
fn changes_pass_a_notice_on() -> Tested {
    the_notice_comes_once(&[], &json!({"changes": about(1)}))
}

#[test]
fn a_click_passes_a_notice_on() -> Tested {
    the_notice_comes_once(&[], &click(1))
}

#[test]
fn a_notice_is_not_lost_when_the_answer_is_a_problem() -> Tested {
    let update = json!({"update": about(0)});
    for refused in [
        json!({"scene": about(1_000)}),
        json!({"changes": about(1_000)}),
        click(2),
    ] {
        the_notice_comes_once(&[refused], &update)?;
    }
    Ok(())
}
