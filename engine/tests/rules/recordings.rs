//! Both engines read and write the same text.

use xpired_engine::events::{Event, Order};

/// One that the Python engine saved.
const RECORDING: &str = include_str!("../../../viewer/tests/battle.jsonl");

#[test]
fn a_recording_of_the_python_engine_is_written_again_in_the_same_bytes() {
    for line in RECORDING.lines() {
        let event = serde_json::from_str::<Event>(line);
        let written = event.and_then(|event| serde_json::to_string(&event));
        assert_eq!(
            written.map_err(|error| error.to_string()).as_deref(),
            Ok(line)
        );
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
    let error = serde_json::from_str::<Event>(&changed).map_err(|error| error.to_string());
    assert!(error.is_err_and(|error| error.contains("unknown field `luck`")));
}
