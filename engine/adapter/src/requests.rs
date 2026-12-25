//! What a program can ask for in JSON, and how it gets the answer.
//!
//! `include/xpired_adapter.h` describes every request for whoever writes the program in C++. A request
//! that is new or that changes has to be in there too, and `tests/cpp/examples.rs` notices when it is not.

#![forbid(unsafe_code)]

use serde::{Deserialize, Serialize};
use uuid::Uuid;
use xpired_engine::events::{Order, TeamId};
use xpired_engine::map_data::Position;
use xpired_mediator::crash::Crash;
use xpired_mediator::log::CodeLocation;
use xpired_mediator::mediator::SimMediator;
use xpired_mediator::players::Players;
use xpired_mediator::problem::{Problem, ProblemKind};

#[cfg(all(feature = "panics-for-tests", not(debug_assertions)))]
compile_error!("A finished build must not have the request that panics on purpose.");

const CRASHED: &str =
    "The game hit a mistake of its own. What was saved is safe, and you can load it.";
const NOT_UNDERSTOOD: &str =
    "The game asked for something in a way that makes no sense. This is a mistake in the game.";

/// Something to do, with everything that it needs. In JSON, it is an object with one name in it:
/// `{"close":{"battle_id":"..."}}`.
///
/// There is one for each function of the [`SimMediator`] that a game needs, and the name is the same.
/// The two that take a seed or a whole setup are left out. Only the sim engine and the save may know a
/// seed, and a game has no use for it.
#[derive(Debug, Deserialize)]
#[serde(rename_all = "snake_case", deny_unknown_fields)]
#[expect(
    clippy::empty_enum_variants_with_brackets,
    reason = "Without them, JSON would have a text and no object: `\"saves\"`"
)]
enum Request {
    StartRandom {
        players: Players,
    },
    StartAgain {
        battle_id: Uuid,
        players: Players,
    },
    Load {
        battle_id: Uuid,
        players: Players,
        orders: Option<usize>,
    },
    Order {
        battle_id: Uuid,
        team: TeamId,
        order: Order,
    },
    Update {
        battle_id: Uuid,
        team: TeamId,
        known: usize,
    },
    Preview {
        battle_id: Uuid,
        team: TeamId,
        unit: u32,
        at: Position,
    },
    Close {
        battle_id: Uuid,
    },
    CloseWithoutSaving {
        battle_id: Uuid,
    },
    Saves {},
    Check {
        battle_id: Uuid,
    },
    #[cfg(feature = "panics-for-tests")]
    PanicForTests {},
}

/// What comes back: `{"answer":...}` when it worked, and `{"problem":{...}}` when it did not.
#[derive(Debug, Serialize)]
#[serde(rename_all = "snake_case")]
enum Reply<Answer> {
    Answer(Answer),
    Problem(Problem),
}

/// Do what a request asks for. The answer is in JSON already, because each request has another type.
pub(crate) fn carry_out(mediator: &mut SimMediator, request: &str) -> Result<String, Problem> {
    let request = serde_json::from_str(request).map_err(|error| not_understood(&error))?;
    Ok(match request {
        Request::StartRandom { players } => answer(mediator.start_random(players)?),
        Request::StartAgain { battle_id, players } => {
            answer(mediator.start_again(battle_id, players)?)
        }
        Request::Load {
            battle_id,
            players,
            orders,
        } => answer(mediator.load(battle_id, players, orders)?),
        Request::Order {
            battle_id,
            team,
            order,
        } => answer(mediator.order(battle_id, team, order)?),
        Request::Update {
            battle_id,
            team,
            known,
        } => answer(mediator.update(battle_id, team, known)?),
        Request::Preview {
            battle_id,
            team,
            unit,
            at,
        } => answer(mediator.preview(battle_id, team, unit, at)?),
        Request::Close { battle_id } => answer(mediator.close(battle_id)?),
        Request::CloseWithoutSaving { battle_id } => {
            answer(mediator.close_without_saving(battle_id)?)
        }
        Request::Saves {} => answer(mediator.saves()?),
        Request::Check { battle_id } => answer(mediator.check(battle_id)?),
        #[cfg(feature = "panics-for-tests")]
        #[expect(
            clippy::panic,
            reason = "It is for the tests of what comes after a panic"
        )]
        Request::PanicForTests {} => panic!("This is on purpose."),
    })
}

#[cfg(feature = "panics-for-tests")]
#[expect(clippy::panic, reason = "The tests are about what comes after a panic")]
fn panic_for_tests() -> String {
    panic!("This is on purpose.")
}

/// Write down an answer for C++.
pub(crate) fn answer<Answer>(answer: Answer) -> String
where
    Answer: Serialize,
{
    json(&Reply::Answer(answer))
}

/// Write down for C++ why there is no answer.
pub(crate) fn refusal(problem: Problem) -> String {
    json(&Reply::<()>::Problem(problem))
}

#[expect(
    clippy::expect_used,
    reason = "It fails only for a type that JSON has no room for, and none of the answers is one"
)]
fn json<Answer>(reply: &Reply<Answer>) -> String
where
    Answer: Serialize,
{
    serde_json::to_string(reply).expect("Every answer can be written as JSON.")
}

/// Whoever called made a mistake. `detail` says which one, for whoever writes the game.
pub(crate) fn not_understood<Detail>(detail: &Detail) -> Problem
where
    Detail: ToString,
{
    Problem {
        kind: ProblemKind::Mistake,
        message: NOT_UNDERSTOOD.to_owned(),
        detail: Some(detail.to_string()),
    }
}

/// What to say about a panic that nobody caught before.
///
/// The sim engine has its panics written into the log of the battle. This one can come from anywhere, so
/// nobody knows whether there is such a log. So where it was is in `detail`.
pub(crate) fn crashed(crash: Crash) -> Problem {
    let detail = match crash.location {
        Some(CodeLocation {
            file,
            line,
            backtrace,
        }) => format!("{}\n{file}:{line}\n{backtrace}", crash.message),
        None => crash.message,
    };
    Problem {
        kind: ProblemKind::Crash,
        message: CRASHED.to_owned(),
        detail: Some(detail),
    }
}
