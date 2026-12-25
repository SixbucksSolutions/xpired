//! That every event has a text, or is in the list of those that have none.

use std::collections::BTreeSet;
use std::error::Error;

use serde_json::{Value, json};
use xpired_engine::battle::Battle;
use xpired_engine::events::Event;
use xpired_scene::showing::{Change, changes_since};

use crate::Tested;
use crate::battles::saved;

const HEADER: &str = include_str!("../../../adapter/include/xpired_adapter.h");

/// Return what both teams are shown in every saved battle.
fn all_changes() -> Result<Vec<Change>, Box<dyn Error>> {
    let mut all = Vec::new();
    for (_, setup, orders) in saved()? {
        let (battle, outcomes) = Battle::replay(setup, orders)?;
        for team in battle.teams() {
            let learned = outcomes.iter().flat_map(|each| each.learned_by(team));
            all.extend(changes_since(&learned.cloned().collect::<Vec<_>>(), 0));
        }
    }
    Ok(all)
}

fn name_of(event: &Event) -> Result<String, Box<dyn Error>> {
    let event = serde_json::to_value(event)?;
    Ok(event["type"].as_str().ok_or("It has no type.")?.to_owned())
}

/// Return the names of all events. Rust lists them when somebody uses one that does not exist: "unknown
/// variant `jump`, expected one of `battle_started`, `team_briefed`".
fn all_names() -> Result<BTreeSet<String>, Box<dyn Error>> {
    let wrong = serde_json::from_value::<Event>(json!({"type": "jump"}));
    let list = wrong.err().ok_or("There is such an event.")?.to_string();
    // Every second part is between two backticks. The first of those is the wrong one.
    let names = list.split('`').skip(1).step_by(2).skip(1);
    Ok(names.map(str::to_owned).collect())
}

/// Return the names in the list of the header. Each of them begins a line, and what follows is further to the
/// right.
fn without_text_in_the_header() -> Result<BTreeSet<String>, Box<dyn Error>> {
    let (_, list) = HEADER
        .split_once("// EVENTS WITHOUT A TEXT.")
        .ok_or("There is no list.")?;
    let lines = list.lines().skip_while(|line| *line != "//").skip(1);
    let lines = lines.take_while(|line| *line != "//");
    let names = lines.filter_map(|line| line.strip_prefix("//   "));
    let names = names.filter(|line| !line.starts_with(' '));
    let names = names.filter_map(|line| line.split_whitespace().next());
    Ok(names.map(str::to_owned).collect())
}

#[test]
fn every_event_has_a_text_or_is_in_the_list_of_the_header() -> Tested {
    let (mut with, mut without) = (BTreeSet::new(), BTreeSet::new());
    for change in all_changes()? {
        let names = if change.text.is_some() {
            &mut with
        } else {
            &mut without
        };
        names.insert(name_of(&change.event)?);
    }
    assert_eq!(without, without_text_in_the_header()?);
    // The battles have each kind of event that a team can learn. So none is missing in this comparison.
    let mut all = all_names()?;
    for never in ["battle_started", "unit_spotted"] {
        assert!(all.remove(never), "No team learns {never}.");
    }
    assert_eq!(with.union(&without).cloned().collect::<BTreeSet<_>>(), all);
    Ok(())
}

#[test]
fn a_text_is_made_of_whole_sentences() -> Tested {
    for change in all_changes()? {
        let Some(text) = &change.text else {
            continue;
        };
        let first = text.chars().next();
        assert!(first.is_some_and(|first| !first.is_lowercase()), "{text}");
        assert!(text.ends_with('.'), "{text}");
        // Only the one who does something can be unknown, and their name comes first.
        assert!(!text.contains(" Somebody"), "{text}");
        // An ID is not for the player, and neither is a name from the code.
        assert!(!text.contains('_'), "{text}");
        let event: Value = serde_json::to_value(&change.event)?;
        if event["unit"] == 0 {
            assert!(text.starts_with("Somebody out of view "), "{text}");
        }
    }
    Ok(())
}
