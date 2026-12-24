//! Questions that were saved with their right answers.
//!
//! Each file in `tests/saved` holds what to ask, and the answer that is expected to the last of it.
//! `tests/compare_engines.py` writes such files, and somebody puts the right answer in.

use std::error::Error;
use std::fs;
use std::io::Write as _;
use std::path::Path;
use std::process::{Command, Stdio};

use serde::Deserialize;
use serde_json::Value;

#[derive(Deserialize)]
struct Saved {
    questions: Vec<Value>,
    expected: Value,
}

#[test]
fn saved_questions_have_their_answers() -> Result<(), Box<dyn Error>> {
    let folder = Path::new(env!("CARGO_MANIFEST_DIR")).join("tests/saved");
    for file in fs::read_dir(folder)? {
        let path = file?.path();
        let saved: Saved = serde_json::from_str(&fs::read_to_string(&path)?)?;
        let found = last_answer(&saved.questions)?;
        if found != saved.expected {
            return Err(format!("{}: the answer was {found}", path.display()).into());
        }
    }
    Ok(())
}

/// Start the program `answers`, write one question to it per line, and read the last answer. A
/// question can need the ones before it: first a map is loaded, and then something is asked about
/// it.
fn last_answer(questions: &[Value]) -> Result<Value, Box<dyn Error>> {
    let mut program = Command::new(env!("CARGO_BIN_EXE_answers"))
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .spawn()?;
    let mut input = program.stdin.take().ok_or("The program has no input.")?;
    for question in questions {
        writeln!(input, "{question}")?;
    }
    // The program stops when its input ends. Without this, both programs would wait for each other.
    drop(input);
    let output = String::from_utf8(program.wait_with_output()?.stdout)?;
    let last = output.lines().last().ok_or("There was no answer.")?;
    Ok(serde_json::from_str(last)?)
}
