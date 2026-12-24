//! Measures the sim engine in Rust on one battle after another, to compare it with the one in
//! Python.
//!
//! It reads one question in JSON from each line and writes one line with the answer.
//! `tests/compare_speed.py` asks them, and `tests/speed_answers.py` does the same for the sim
//! engine in Python. The clock runs only while the sim engine works, and not while a question or an
//! answer is on its way.

use std::collections::BTreeMap;
use std::error::Error;
use std::io::{self, BufRead as _, Write as _};
use std::iter;
use std::time::Instant;

use serde::{Deserialize, Serialize};
use xpired_engine::battle::Battle;
use xpired_engine::bots::play;
use xpired_engine::errors::IllegalOrderError;
use xpired_engine::events::Outcome;
use xpired_engine::recordings::{Recording, Step, read, write, write_event};
use xpired_engine::scenario::new_battle;
use xpired_engine::seed::Seed;

#[derive(Deserialize)]
#[serde(tag = "ask", rename_all = "snake_case", deny_unknown_fields)]
/// What to measure. A recording is a text with one event on each line. One with only a setup is a
/// battle that has yet to start.
enum Question {
    Map {
        seed: Seed,
    },
    /// Start a battle and let bots play it to its end.
    Play {
        recording: String,
    },
    Replay {
        recording: String,
    },
    /// Give the recorded orders again, and list after each one what can be done next.
    Orders {
        recording: String,
    },
    /// Read a saved battle, run it again and list what can be done next.
    Load {
        recording: String,
    },
}

#[derive(Serialize)]
#[serde(untagged)]
enum Answer {
    Measured { times: Times, recording: String },
    Failed { error: String },
}

/// How many nanoseconds each kind of work took, every time it was done.
type Times = BTreeMap<&'static str, Vec<u128>>;

#[derive(Default)]
struct Clock {
    times: Times,
}

impl Clock {
    fn time<T>(&mut self, name: &'static str, work: impl FnOnce() -> T) -> T {
        let start = Instant::now();
        let result = work();
        let time = start.elapsed();
        self.times.entry(name).or_default().push(time.as_nanos());
        result
    }
}

fn main() -> io::Result<()> {
    let mut output = io::stdout().lock();
    for line in io::stdin().lock().lines() {
        let answer = answer(&line?).unwrap_or_else(|error| Answer::Failed {
            error: error.to_string(),
        });
        serde_json::to_writer(&mut output, &answer)?;
        writeln!(output)?;
        output.flush()?;
    }
    Ok(())
}

fn answer(line: &str) -> Result<Answer, Box<dyn Error>> {
    let mut clock = Clock::default();
    let recording = match serde_json::from_str(line)? {
        Question::Map { seed } => {
            let setup = clock.time("map", || new_battle(seed));
            let setup = setup.map_err(|error| format!("Seed {seed}: {error}"))?;
            write_event(&setup.into(), "")?
        }
        Question::Play { recording } => {
            let Recording { setup, .. } = read(&recording)?;
            let (mut battle, start) = clock.time("start", || Battle::new(setup))?;
            let mut steps = vec![(start, String::new())];
            steps.extend(clock.time("play", || play(&mut battle))?);
            clock.time("write", || write(&steps))?
        }
        Question::Replay { recording } => {
            let recorded = clock.time("read", || read(&recording))?;
            let (setup, orders) = (recorded.setup, recorded.orders);
            let (_, outcomes) = clock.time("replay", || Battle::replay(setup, orders))?;
            write(&with_reasons(outcomes, recorded.reasons))?
        }
        Question::Orders { recording } => {
            let recorded = read(&recording)?;
            let (mut battle, start) = Battle::new(recorded.setup)?;
            let mut outcomes = vec![start];
            for order in recorded.orders {
                let (outcome, _) = clock.time("orders", || {
                    // Nobody reads the choices here. A game needs them after every order, so the
                    // player waits for them too.
                    let outcome = battle.submit(order)?;
                    Ok::<_, IllegalOrderError>((outcome, battle.choices()))
                })?;
                outcomes.push(outcome);
            }
            write(&with_reasons(outcomes, recorded.reasons))?
        }
        Question::Load { recording } => {
            let (outcomes, reasons, _) = clock.time("load", || -> Result<_, Box<dyn Error>> {
                let recorded = read(&recording)?;
                let (battle, outcomes) = Battle::replay(recorded.setup, recorded.orders)?;
                Ok((outcomes, recorded.reasons, battle.choices()))
            })?;
            write(&with_reasons(outcomes, reasons))?
        }
    };
    Ok(Answer::Measured {
        times: clock.times,
        recording,
    })
}

/// Put the reasons next to what came of the orders. The start of the battle, which comes first, has
/// none.
fn with_reasons(outcomes: Vec<Outcome>, reasons: Vec<String>) -> Vec<Step> {
    let reasons = iter::once(String::new()).chain(reasons);
    outcomes.into_iter().zip(reasons).collect()
}
