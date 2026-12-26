#![expect(clippy::print_stdout, reason = "A command line prints")]

use std::cmp::Reverse;
use std::collections::{BTreeMap, BTreeSet};
use std::error::Error;
use std::hint::black_box;
use std::time::{Duration, Instant};
use std::{env, fs};

use pprof::{Frames, ProfilerGuard, Symbol};
use xpired_engine::battle::Battle;
use xpired_engine::bots::play;
use xpired_engine::recordings::{Recording, read, write};
use xpired_engine::scenario::new_battle;

/// The battle that `tests/compare_speed.py` makes larger, too.
const SEED: u32 = 32;
const TIME: Duration = Duration::from_secs(10);
/// This makes about 2000 samples, so a share is right to within 2 or 3 percent. It is a prime number,
/// so that the samples do not keep step with something that happens at regular times.
const SAMPLES_PER_SECOND: i32 = 199;
/// Functions with less than this are left out, in percent.
const LEAST: usize = 1;
/// How many letters of a name are printed. The names of iterators can have thousands.
const LONGEST_NAME: usize = 120;

/// In how many samples a function was at work.
#[derive(Clone, Copy, Default)]
struct Samples {
    itself: usize,
    /// These count too when it had called another function, and that one was at work.
    with_calls: usize,
}

pub(crate) fn main() -> Result<(), Box<dyn Error>> {
    let Recording { setup, orders, .. } = read(&recording()?)?;
    let profiler = ProfilerGuard::new(SAMPLES_PER_SECOND)?;
    let start = Instant::now();
    let mut times = 0_u32;
    while start.elapsed() < TIME {
        black_box(Battle::replay(setup.clone(), orders.clone()))?;
        times += 1;
    }
    let each = start.elapsed() / times;
    let report = profiler.report().build()?;

    let mut all = 0;
    let mut functions: BTreeMap<String, Samples> = BTreeMap::new();
    #[expect(clippy::iter_over_hash_type, reason = "A sum is the same in any order")]
    for (frames, &count) in &report.data {
        let count = usize::try_from(count)?;
        all += count;
        let names = names(frames);
        if let Some(name) = names.first() {
            functions.entry(name.clone()).or_default().itself += count;
        }
        // A function that calls itself is there more than once, and counts once.
        for name in BTreeSet::from_iter(names) {
            functions.entry(name).or_default().with_calls += count;
        }
    }
    let percent = |samples: usize| (samples * 100 + all / 2) / all;
    let mut lines: Vec<(usize, usize, String)> = functions
        .into_iter()
        .map(|(name, samples)| (percent(samples.itself), percent(samples.with_calls), name))
        .filter(|&(_, with_calls, _)| with_calls >= LEAST)
        .collect();
    lines.sort_by_key(|&(itself, with_calls, _)| Reverse((itself, with_calls)));

    println!("{} orders, played again {times} times", orders.len());
    println!("{} microseconds each time, {all} samples", each.as_micros());
    println!();
    println!("Itself  With calls  Function");
    for (itself, with_calls, name) in lines {
        let name: String = name.chars().take(LONGEST_NAME).collect();
        println!("{itself:>5}%  {with_calls:>9}%  {name}");
    }
    Ok(())
}

/// Read the recording that the command line names, or let two bots play a battle.
fn recording() -> Result<String, Box<dyn Error>> {
    if let Some(path) = env::args_os().nth(1) {
        return Ok(fs::read_to_string(path)?);
    }
    let (mut battle, start) = Battle::new(new_battle(SEED.into())?)?;
    let mut steps = vec![(start, String::new())];
    steps.extend(play(&mut battle)?);
    Ok(write(&steps)?)
}

/// List the functions that a sample found, from the one at work to the one that `main` had called.
///
/// Each frame is one function in the finished program. It has several symbols when the compiler has
/// inlined others into it, and the function itself is the last one. We MUST NOT count the others:
/// pprof puts samples with the same frames together, and keeps the inlined functions of only the
/// first one.
fn names(frames: &Frames) -> Vec<String> {
    let functions = frames.frames.iter().filter_map(|frame| frame.last());
    functions
        .map(Symbol::name)
        .take_while(|name| name != concat!(module_path!(), "::main"))
        .map(|name| name.replace("xpired_engine::", ""))
        .collect()
}
