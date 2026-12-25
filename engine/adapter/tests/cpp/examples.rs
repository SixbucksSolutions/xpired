//! The header describes every request with an example. Here, all of them are tried, so that none can be wrong.

use std::collections::BTreeSet;
use std::error::Error;
use std::fs;

use serde_json::{Deserializer, Value, json};
use uuid::Uuid;
use xpired_mediator::players::person_against_bot;
use xpired_mediator::problem::ProblemKind;

use crate::Tested;
use crate::battles::{battle_with_everything, small_battle};
use crate::folder::Folder;
use crate::game::{Game, finished};

const HEADER: &str = include_str!("../../include/xpired_adapter.h");
/// The ID that the examples have for a battle that is there already.
const ID: &str = "0b5e2f6c-8a41-4a1d-9d0e-3c7b6f1a2e94";

/// Return what follows this word in the header, each time that a line begins with it. It is one value in JSON,
/// and can go on in the next lines. In the examples, the ID is replaced by the one of a real battle.
fn examples(word: &str, id: Uuid) -> Result<Vec<Value>, Box<dyn Error>> {
    let lines = HEADER.lines().map(|line| line.trim_start_matches("//"));
    let text = lines.collect::<Vec<_>>().join("\n");
    let text = text.replace(ID, &id.to_string());
    let mut found = Vec::new();
    for part in text.split(&format!("\n {word}: ")).skip(1) {
        let mut values = Deserializer::from_str(part).into_iter();
        found.push(values.next().ok_or("There is no example.")??);
    }
    Ok(found)
}

/// Say what is in an example and not in the real thing, or the other way around. Only names and types count,
/// because the numbers are others in every battle.
///
/// A list in an example shows some of what can be in there. So each thing in it has to look like one of the
/// real ones.
fn difference(example: &Value, real: &Value) -> Option<String> {
    match (example, real) {
        (Value::Object(example), Value::Object(real)) => {
            if !example.keys().eq(real.keys()) {
                return Some(format!("{example:?} has other names than {real:?}"));
            }
            let mut pairs = example.values().zip(real.values());
            pairs.find_map(|(example, real)| difference(example, real))
        }
        (Value::Array(example), Value::Array(real)) => example.iter().find_map(|example| {
            let mut differences = real.iter().map(|real| difference(example, real));
            let is_there = differences.any(|difference| difference.is_none());
            (!is_there).then(|| format!("{example} is not like any of {real:?}"))
        }),
        (Value::Null, Value::Null)
        | (Value::Bool(_), Value::Bool(_))
        | (Value::Number(_), Value::Number(_))
        | (Value::String(_), Value::String(_)) => None,
        _ => Some(format!("{example} is of another type than {real}")),
    }
}

/// Return the names that exist, in the order of the alphabet. Rust lists them all when somebody uses one that
/// does not exist: "unknown variant `jump`, expected one of `move`, `shoot`".
fn names_in(detail: &str) -> Vec<&str> {
    // Every second part is between two backticks. The first of those is the wrong one.
    let mut names: Vec<_> = detail.split('`').skip(1).step_by(2).skip(1).collect();
    names.sort_unstable();
    names
}

fn load(game: &mut Game, id: Uuid) -> Tested {
    let players = person_against_bot();
    game.answer(&json!({"load": {"battle_id": id, "players": players, "orders": 0}}))?;
    Ok(())
}

#[test]
fn every_request_in_the_header_gets_the_answer_that_it_shows() -> Tested {
    let folder = Folder::new();
    let id = small_battle(&folder)?;
    let requests = examples("Request", id)?;
    let answers = examples("Answer", id)?;
    assert_eq!(requests.len(), answers.len());
    // She writes a save to `save.tmp` first. A folder with that name makes it fail.
    let in_the_way = folder.file(id, "save.tmp");
    let mut names = Vec::new();
    finished()?.play(&folder, |game| {
        for (request, answer) in requests.iter().zip(&answers) {
            let name = request.as_object().and_then(|names| names.keys().next());
            let name = name.ok_or("A request has a name.")?.as_str();
            load(game, id)?;
            if name == "close_without_saving" {
                fs::create_dir_all(&in_the_way)?;
                let order = json!({"type": "overwatch", "unit": 1});
                let order = json!({"battle_id": id, "team": "soldiers", "order": order});
                game.answer(&json!({ "order": order }))?;
            }
            let real = json!({"answer": game.answer(request)?});
            if name == "close_without_saving" {
                fs::remove_dir(&in_the_way)?;
            }
            assert_eq!(difference(answer, &real), None, "{name}");
            names.push(name);
        }
        let problem = game.problem(&json!({"list_requests": {}}))?;
        let real = names_in(problem["detail"].as_str().unwrap_or_default());
        names.sort_unstable();
        assert_eq!(names, real, "The header has each of them.");
        Ok(())
    })
}

#[test]
fn every_order_in_the_header_is_understood() -> Tested {
    let folder = Folder::new();
    let id = small_battle(&folder)?;
    let mut names = Vec::new();
    finished()?.play(&folder, |game| {
        let give = |game: &mut Game, order: &Value| {
            load(game, id)?;
            let order = json!({"battle_id": id, "team": "soldiers", "order": order});
            game.send(json!({ "order": order }).to_string().as_bytes())
        };
        for order in examples("Order", id)? {
            let reply: Value = serde_json::from_str(&give(game, &order)?)?;
            let name = order["type"].as_str().unwrap_or_default().to_owned();
            // The weapon is full, and there is no door.
            let is_refused = ["reload", "use_door"].contains(&name.as_str());
            let expected = if is_refused {
                json!("refused")
            } else {
                Value::Null
            };
            assert_eq!(reply["problem"]["kind"], expected, "{order}: {reply}");
            names.push(name);
        }
        let reply: Value = serde_json::from_str(&give(game, &json!({"type": "list_orders"}))?)?;
        let real = names_in(reply["problem"]["detail"].as_str().unwrap_or_default());
        names.sort_unstable();
        assert_eq!(names, real, "The header has each of them.");
        Ok(())
    })
}

/// The battle has one of everything, and each example is a real thing from it.
#[test]
fn every_thing_in_the_header_is_in_a_real_scene() -> Tested {
    let folder = Folder::new();
    let id = battle_with_everything(&folder)?;
    finished()?.play(&folder, |game| {
        let players = person_against_bot();
        game.answer(&json!({"load": {"battle_id": id, "players": players}}))?;
        let about = |known: &Value| json!({"battle_id": id, "team": "soldiers", "known": known});
        let known = &game.answer(&json!({"update": about(&json!(0))}))?["known"];
        let scene = &game.answer(&json!({"scene": about(known)}))?["scene"];
        let kinds = [
            ("tiles", "Tile"),
            ("obstacles", "Obstacle"),
            ("links", "Link"),
            ("buildings", "Building"),
            ("units", "Unit"),
            ("markers", "Marker"),
        ];
        let names = scene.as_object().ok_or("It is no object.")?.keys();
        let described: BTreeSet<_> = kinds.iter().map(|&(name, _)| name).collect();
        assert_eq!(
            names.map(String::as_str).collect::<BTreeSet<_>>(),
            described
        );
        for (name, word) in kinds {
            let real = scene[name].as_array().ok_or("It is no list.")?;
            let examples = examples(word, id)?;
            assert!(!examples.is_empty(), "{word}");
            for example in examples {
                assert!(real.contains(&example), "{example} is none of {real:?}");
            }
        }
        Ok(())
    })
}

#[test]
fn the_problem_in_the_header_is_a_real_one() -> Tested {
    let folder = Folder::new();
    let id = small_battle(&folder)?;
    finished()?.play(&folder, |game| {
        let real = game.problem(&json!({"close": {"battle_id": id}}))?;
        assert_eq!(examples("Problem", id)?, [json!({ "problem": real })]);
        Ok(())
    })
}

/// In the list of the header, each kind begins a line, and what it means goes on further to the right.
#[test]
fn every_kind_of_problem_is_in_the_header() -> Tested {
    let (_, list) = HEADER.split_once("// The kinds:\n").ok_or("No list.")?;
    let lines = list.lines().map_while(|line| line.strip_prefix("//"));
    let lines = lines.take_while(|line| line.is_empty() || line.starts_with("   "));
    let begun = lines.filter_map(|line| line.strip_prefix("   "));
    let begun = begun.filter(|line| !line.starts_with(' '));
    let mut names: Vec<_> = begun
        .filter_map(|line| line.split_whitespace().next())
        .collect();
    names.sort_unstable();
    let real = serde_json::from_value::<ProblemKind>(json!("list_kinds"));
    let real = real.err().ok_or("There is no such kind.")?.to_string();
    assert_eq!(names, names_in(&real), "The header has each of them.");
    Ok(())
}
