//! What happens when a game asks for something in a way that makes no sense.

use serde_json::{Value, json};

use crate::Tested;
use crate::battles::small_battle;
use crate::folder::Folder;
use crate::game::{finished, for_tests};

const MESSAGE: &str =
    "The game asked for something in a way that makes no sense. This is a mistake in the game.";

/// Each is a request, and what `detail` has to say about it.
const REQUESTS: [(&[u8], &str); 16] = [
    (b"", "EOF"),
    (b"Fire!", "expected value"),
    (br#"{"saves":{}"#, "EOF"),
    (b"\xFF\xFE", "`request` is not UTF-8"),
    (br#""saves""#, "unit variant"),
    (b"[]", "expected"),
    // It is no request, and there is no way to choose the seed.
    (br#"{"start":{"seed":"3"}}"#, "unknown variant `start`"),
    (br#"{"saves":{},"saves":{}}"#, "expected"),
    (br#"{"close":{}}"#, "missing field `battle_id`"),
    (br#"{"saves":{"seed":"3"}}"#, "unknown field `seed`"),
    (br#"{"close":{"battle_id":"3"}}"#, "invalid length"),
    (br#"{"start_random":{"players":{"animals":"person"}}}"#, "unknown variant `animals`"),
    (br#"{"start_random":{"players":{"aliens":"nobody"}}}"#, "unknown variant `nobody`"),
    (
        br#"{"order":{"battle_id":"0b5e2f6c-8a41-4a1d-9d0e-3c7b6f1a2e94","team":"aliens","order":{"type":"jump"}}}"#,
        "unknown variant `jump`",
    ),
    (
        br#"{"order":{"battle_id":"0b5e2f6c-8a41-4a1d-9d0e-3c7b6f1a2e94","team":"aliens","order":{"type":"reload"}}}"#,
        "missing field `unit`",
    ),
    (
        br#"{"order":{"battle_id":"0b5e2f6c-8a41-4a1d-9d0e-3c7b6f1a2e94","team":"aliens","order":{"type":"end_turn","unit":1}}}"#,
        "unknown field `unit`",
    ),
];

#[test]
fn a_request_that_makes_no_sense_is_a_problem_that_says_why() -> Tested {
    finished()?.play(&Folder::new(), |game| {
        // So many brackets would need more memory than a thread has for its functions.
        let brackets = "[".repeat(1_000_000);
        let requests = REQUESTS
            .into_iter()
            .chain([(brackets.as_bytes(), "expected")]);
        for (request, expected) in requests {
            let shown = String::from_utf8_lossy(request.get(..200).unwrap_or(request));
            let reply: Value = serde_json::from_str(&game.send(request)?)?;
            let problem = &reply["problem"];
            assert_eq!(problem["kind"], "mistake", "{shown}: {reply}");
            // The player gets the same text for all of them.
            assert_eq!(problem["message"], MESSAGE, "{shown}");
            let detail = problem["detail"].as_str().unwrap_or_default();
            assert!(detail.contains(expected), "{shown}: {detail}");
            assert_eq!(game.answer(&json!({"saves": {}}))?, json!([]));
        }
        Ok(())
    })
}

/// What is drawn is worked out in the Adapter, where a panic would close the battle. So these mistakes have to
/// be noticed before.
#[test]
fn a_mistake_about_a_scene_or_a_click_leaves_the_battle_open() -> Tested {
    let folder = Folder::new();
    let id = small_battle(&folder)?;
    finished()?.play(&folder, |game| {
        let players = json!({"soldiers": "person", "aliens": "hunter_bot"});
        game.answer(&json!({"load": {"battle_id": id, "players": players}}))?;
        let about = |known: u64| json!({"battle_id": id, "team": "soldiers", "known": known});
        let known = game.answer(&json!({"update": about(0)}))?["known"].as_u64();
        let known = known.ok_or("There is no number.")?;
        let click = |unit: u32| {
            json!({"battle_id": id, "team": "soldiers", "unit": unit, "on": {"unit": 2},
                "throwing": false})
        };
        for (request, expected) in [
            (json!({"scene": about(known + 1)}), "the team has learned"),
            (json!({"changes": about(known + 1)}), "the team has learned"),
            (json!({"click": click(2)}), "Unit 2 is not on this team."),
            (json!({"click": click(77)}), "Unit 77 is not on this team."),
        ] {
            let problem = game.problem(&request)?;
            assert_eq!(problem["kind"], "mistake", "{request}");
            let detail = problem["detail"].as_str().unwrap_or_default();
            assert!(detail.contains(expected), "{request}: {detail}");
        }
        // These two are the first and the last moment that there is.
        let nothing = game.answer(&json!({"scene": about(0)}))?;
        assert_eq!(nothing["turn"], Value::Null);
        assert_eq!(nothing["scene"]["units"], json!([]));
        let all = game.answer(&json!({"changes": about(known)}))?;
        assert_eq!(all["changes"], json!([]));

        // While the others move, and when the battle is over, a click means nothing.
        let last = json!({"type": "end_turn"});
        while game.answer(&json!({"update": about(0)}))?["is_over"] == false {
            let order = json!({"battle_id": id, "team": "soldiers", "order": last});
            game.answer(&json!({ "order": order }))?;
        }
        let order = &game.answer(&json!({"click": click(1)}))?["order"];
        assert_eq!(order, &Value::Null);
        Ok(())
    })
}

#[test]
fn a_null_pointer_is_a_problem() -> Tested {
    let mut command = for_tests()?.command("null", &Folder::new())?;
    let done = command.output()?;
    let errors = String::from_utf8_lossy(&done.stderr);
    assert!(done.status.success(), "{errors}");
    let problem = |name: &str| {
        let detail = format!("`{name}` is a null pointer.");
        json!({"problem": {"kind": "mistake", "message": MESSAGE, "detail": detail}})
    };
    let expected = [
        problem("adapter"),
        problem("folder"),
        // Whoever forgets to look at the answer has no Adapter, and not something else that looks like one.
        Value::Null,
        problem("build"),
        problem("adapter"),
        problem("request"),
        json!({"answer": []}),
    ];
    let output = String::from_utf8(done.stdout)?;
    let lines = output.lines().map(serde_json::from_str);
    let lines: Vec<Value> = lines.collect::<Result<_, _>>()?;
    assert_eq!(lines, expected);
    Ok(())
}
