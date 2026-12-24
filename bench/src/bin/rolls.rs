//! How long one roll of the dice takes, which is ChaCha20 and little else.

use std::{hint::black_box, time::Instant};
use xpired_engine::{
    seed::Seed,
    seeded_random::{Purpose, SeededRandom},
};

fn main() {
    const ROLLS: u32 = 50_000_000;
    for _ in 0..5 {
        let mut random = SeededRandom::new(Seed::from(7), Purpose::Battle);
        let start = Instant::now();
        let mut sum = 0_i64;
        for _ in 0..ROLLS {
            sum += i64::from(random.roll(black_box(1), black_box(100)));
        }
        let nanoseconds = start.elapsed().as_secs_f64() * 1e9 / f64::from(ROLLS);
        assert_eq!(sum, 2_524_980_334, "The rolls are not the ones we know");
        println!("Rolls: {nanoseconds:.3} ns each");
    }
}
