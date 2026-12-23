//! Both engines read and write the same text.

use std::iter;

use xpired_engine::battle::Battle;
use xpired_engine::events::Order;
use xpired_engine::recordings::{read, read_event, write, write_event};

/// One that the Python engine saved.
const RECORDING: &str = include_str!("../../../viewer/tests/battle.jsonl");

#[test]
fn a_recording_of_the_python_engine_is_written_again_in_the_same_bytes() {
    for line in RECORDING.lines() {
        let event = read_event(line);
        let written = event.and_then(|(event, why)| write_event(&event, &why));
        let written = written.map_err(|error| error.to_string());
        assert_eq!(written, Ok(format!("{line}\n")));
    }
}

#[test]
fn a_recorded_battle_of_the_python_engine_runs_again_in_the_same_bytes() {
    let Ok(recording) = read(RECORDING) else {
        unreachable!("The Python engine wrote it.");
    };
    let Ok((_, outcomes)) = Battle::replay(recording.setup, recording.orders) else {
        unreachable!("Every order was allowed.");
    };
    let reasons = iter::once(String::new()).chain(recording.reasons);
    let steps: Vec<_> = outcomes.into_iter().zip(reasons).collect();
    assert_eq!(write(&steps).ok().as_deref(), Some(RECORDING));
}

#[test]
fn a_recording_without_a_setup_or_in_another_format_is_refused() {
    let refusal = |text: &str| read(text).map_or_else(|error| error.to_string(), |_| String::new());
    let without_a_setup = refusal(r#"{"type":"reloaded","unit":1}"#);
    assert!(without_a_setup.contains("starts with a battle_started event"));
    assert!(refusal("").contains("starts with a battle_started event"));
    // The message names the format even when that format has other fields too.
    for rest in ["", r#""luck":1,"#] {
        let other = format!(r#""format":13,{rest}"#);
        let found = refusal(&RECORDING.replacen(r#""format":14,"#, &other, 1));
        assert!(found.contains("reads format 14, not 13"), "{found}");
    }
}

#[test]
fn an_order_or_a_setup_with_an_unknown_field_is_refused() {
    let order = |text| serde_json::from_str::<Order>(text).ok();
    assert_eq!(order(r#"{"type":"end_turn"}"#), Some(Order::EndTurn {}));
    assert_eq!(order(r#"{"type":"end_turn","unit":1}"#), None);
    assert_eq!(order(r#"{"type":"reload","unit":1,"door":2}"#), None);
    assert_eq!(order(r#"{"type":"rest","unit":1}"#), None);

    let setup = RECORDING.lines().next().unwrap_or_default();
    let changed = setup.replacen(r#""version":"#, r#""luck":1,"version":"#, 1);
    let error = read_event(&changed).map_err(|error| error.to_string());
    assert!(error.is_err_and(|error| error.contains("unknown field `luck`")));
}
