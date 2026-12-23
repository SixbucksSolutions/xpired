//! Measures the engine on one battle after another, next to another engine.
//!
//! It reads one question in JSON from each line and writes one line with the answer.
//! `tests/compare_speed.py` asks them, and `tests/speed_answers.py` does the same for the Python
//! engine. The clock runs only while the engine works, and not while a question or an answer is on
//! its way.

use std::collections::BTreeMap;
use std::error::Error;
use std::io::{self, BufRead as _, Write as _};
use std::time::Instant;

use serde::{Deserialize, Serialize};
use xpired_engine::battle::Battle;
use xpired_engine::bots::play;
use xpired_engine::errors::{BadSetupError, IllegalOrderError};
use xpired_engine::events::{BattleStarted, Event};
use xpired_engine::scenario::new_battle;

/// A recording has one event on each line. One with only a setup is a battle that has yet to start.
#[derive(Deserialize)]
#[serde(tag = "ask", rename_all = "snake_case", deny_unknown_fields)]
enum Question {
    /// Set up the battle for a seed.
    Map { seed: u32 },
    /// Start a battle and let bots play it to its end.
    Play { recording: String },
    /// Read a recording and run it again.
    Replay { recording: String },
    /// Give the recorded orders again, and list after each one what can be done next.
    Orders { recording: String },
    /// Read a saved battle, run it again and list what can be done next.
    Load { recording: String },
}

#[derive(Serialize)]
#[serde(untagged)]
enum Answer {
    /// How long everything took, and the recording that came out.
    Measured {
        times: Times,
        recording: String,
    },
    Failed {
        error: String,
    },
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
            let setup = clock.time("map", || new_battle(seed))?;
            write(&[setup.into()])?
        }
        Question::Play { recording } => {
            let setup = setup_of(&read(&recording)?)?;
            let mut battle = clock.time("start", || Battle::new(setup))?;
            clock.time("play", || play(&mut battle))?;
            clock.time("write", || write(battle.events()))?
        }
        Question::Replay { recording } => {
            let events = clock.time("read", || read(&recording))?;
            write(clock.time("replay", || Battle::replay(&events))?.events())?
        }
        Question::Orders { recording } => {
            let events = read(&recording)?;
            let mut battle = Battle::new(setup_of(&events)?)?;
            for event in events {
                if let Event::OrderGiven { order, why, .. } = event {
                    clock.time("orders", || {
                        battle.submit(order, &why)?;
                        Ok::<_, IllegalOrderError>(battle.choices())
                    })?;
                }
            }
            write(battle.events())?
        }
        Question::Load { recording } => {
            let (battle, _) = clock.time("load", || -> Result<_, Box<dyn Error>> {
                let battle = Battle::replay(&read(&recording)?)?;
                let choices = battle.choices();
                Ok((battle, choices))
            })?;
            write(battle.events())?
        }
    };
    Ok(Answer::Measured {
        times: clock.times,
        recording,
    })
}

fn setup_of(events: &[Event]) -> Result<BattleStarted, BadSetupError> {
    match events.first() {
        Some(Event::BattleStarted(setup)) => Ok(setup.as_ref().clone()),
        _ => Err("A battle starts with a setup.".to_owned().into()),
    }
}

fn read(recording: &str) -> serde_json::Result<Vec<Event>> {
    recording.lines().map(serde_json::from_str).collect()
}

fn write(events: &[Event]) -> serde_json::Result<String> {
    let mut recording = String::new();
    for event in events {
        recording.push_str(&serde_json::to_string(event)?);
        recording.push('\n');
    }
    Ok(recording)
}
