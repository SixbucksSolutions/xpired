//! What is no recording. `saved_battles` has those that are.

use xpired_engine::events::Order;
use xpired_engine::recordings::{FORMAT, read, read_event};

const RECORDING: &str = include_str!("../../../viewer/tests/battle.jsonl");

#[test]
fn a_recording_without_a_setup_or_in_another_format_is_refused() {
    let refusal = |text: &str| read(text).map_or_else(|error| error.to_string(), |_| String::new());
    let without_a_setup = refusal(r#"{"type":"reloaded","unit":1}"#);
    assert!(without_a_setup.contains("starts with a battle_started event"));
    assert!(refusal("").contains("starts with a battle_started event"));
    // The message names the format even when that format has other fields too, such as this `luck`.
    let right = format!(r#""format":{FORMAT},"#);
    for rest in ["", r#""luck":1,"#] {
        let other = format!(r#""format":{},{rest}"#, FORMAT - 1);
        let found = refusal(&RECORDING.replacen(&right, &other, 1));
        let expected = format!("reads format {FORMAT}, not {}", FORMAT - 1);
        assert!(found.contains(&expected), "{found}");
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
