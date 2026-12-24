//! How many battles a second the Rust engine plays, with nothing else in between.
//!
//!     battles THREADS ROUNDS
//!
//! Each round is the 600 battles with seeds 0 to 599, from the seed to the winner. Every thread
//! takes the next battle as soon as it is done with one.

use std::{
    env,
    hash::{DefaultHasher, Hasher as _},
    hint::black_box,
    sync::atomic::{AtomicU32, Ordering},
    thread,
    time::Instant,
};
use xpired_engine::{
    battle::Battle,
    bots::play,
    recordings::{Step, write},
    scenario::new_battle,
    seed::Seed,
};

const SEEDS: u32 = 600;

fn battle(seed: u32) -> Vec<Step> {
    let setup = new_battle(Seed::from(seed)).expect("every seed makes a map");
    let (mut battle, start) = Battle::new(setup).expect("every setup starts");
    let mut steps = vec![(start, String::new())];
    steps.extend(play(&mut battle).expect("bots keep to the rules"));
    steps
}

/// Play this many battles on every thread, and return what `each` made of them, added up.
fn run(threads: u32, battles: u32, each: impl Fn(Vec<Step>) -> u64 + Sync) -> u64 {
    let next = AtomicU32::new(0);
    let work = || {
        let mut sum = 0_u64;
        loop {
            let number = next.fetch_add(1, Ordering::Relaxed);
            if number >= battles {
                return sum;
            }
            sum = sum.wrapping_add(each(battle(number % SEEDS)));
        }
    };
    thread::scope(|scope| {
        let running: Vec<_> = (0..threads).map(|_| scope.spawn(work)).collect();
        running
            .into_iter()
            .map(|each| each.join().expect("no thread panics"))
            .fold(0, u64::wrapping_add)
    })
}

fn main() {
    let mut arguments = env::args()
        .skip(1)
        .map(|each| each.parse().expect("a number"));
    let threads = arguments.next().expect("how many threads");
    let rounds: u32 = arguments.next().expect("how many rounds");

    // Without the clock: warm up, and show that every computer plays the same battles.
    let print = run(threads, SEEDS, |steps| {
        let mut hasher = DefaultHasher::new();
        hasher.write(
            write(&steps)
                .expect("every battle can be written")
                .as_bytes(),
        );
        hasher.finish()
    });
    let battles = SEEDS * rounds;
    let start = Instant::now();
    run(threads, battles, |steps| {
        black_box(steps);
        0
    });
    let seconds = start.elapsed().as_secs_f64();
    println!(
        "Battles: {threads} at a time, {:.2} a second, {battles} in {seconds:.2} s, print {print:016x}",
        f64::from(battles) / seconds
    );
}
