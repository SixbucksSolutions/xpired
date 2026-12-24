//! `ChaCha20` and its seeds. The facts come from RFC 8439 and from OpenSSL.
//!
//! `ChaCha20` turns a seed into a long row of numbers that look random and are the same on every
//! computer. Whether they are the right ones cannot be seen by looking at them. So `dice.json` has
//! numbers that others worked out, and the tests compare ours with them.

use std::array;
use std::iter::repeat_with;

use proptest::prelude::*;
use serde::Deserialize;
use xpired_engine::battle::Battle;
use xpired_engine::errors::BadSeedError;
use xpired_engine::seed::Seed;
use xpired_engine::seeded_random::{Purpose, SeededRandom, block};

use crate::helpers::{alien, at, field, setup, soldier};

#[derive(Deserialize)]
struct Facts {
    published: Vec<Published>,
    streams: Vec<Stream>,
    bad_seeds: Vec<String>,
}

/// One block as RFC 8439 shows it. A block is 16 numbers, and `counter` says which block it is.
#[derive(Deserialize)]
struct Published {
    key: String,
    counter: u32,
    nonce: String,
    block: String,
}

/// The numbers that OpenSSL makes from a seed, beginning with the block `first_block`.
#[derive(Deserialize)]
struct Stream {
    seed: Seed,
    purpose: Purpose,
    first_block: u32,
    numbers: String,
}

fn facts() -> Facts {
    serde_json::from_str(include_str!("dice.json")).unwrap_or_else(|error| unreachable!("{error}"))
}

fn bytes<const COUNT: usize>(digits: &str) -> [u8; COUNT] {
    array::from_fn(|at| {
        let pair = digits.get(2 * at..2 * at + 2).unwrap_or_default();
        u8::from_str_radix(pair, 16).unwrap_or_else(|error| unreachable!("{pair:?}: {error}"))
    })
}

/// Read numbers of 4 bytes that are written with their lowest byte first, as in RFC 8439.
/// `10f1e7e4` is 0xE4E7F110.
fn numbers(digits: &str) -> Vec<u32> {
    let number = |at| {
        let four: [u8; 4] = bytes(digits.get(at..).unwrap_or_default());
        four.iter()
            .rev()
            .fold(0, |all, &byte| (all << 8) | u32::from(byte))
    };
    (0..digits.len()).step_by(8).map(number).collect()
}

/// Return the next number of 32 bits as it is. A roll over every `i32` has 2^32 choices, one for
/// each number, so nothing of it is lost.
fn whole_number(random: &mut SeededRandom) -> u32 {
    random.roll(i32::MIN, i32::MAX).abs_diff(i32::MIN)
}

#[test]
fn blocks_match_the_published_ones() {
    let published = facts().published;
    assert_eq!(published.len(), 6);
    for each in published {
        let found = block(&bytes(&each.key), each.counter, &bytes(&each.nonce));
        assert_eq!(found.to_vec(), numbers(&each.block));
    }
}

#[test]
fn seeds_give_the_numbers_of_openssl() {
    for stream in facts().streams {
        // One of the streams begins at the last block there is. The dice always start at the first
        // one, and only the test in `seeded_random.rs` can move them there.
        if stream.first_block > 0 {
            continue;
        }
        let expected = numbers(&stream.numbers);
        assert!(expected.len() > 32, "This has to reach the third block");
        let mut random = SeededRandom::new(stream.seed, stream.purpose);
        let found: Vec<u32> = repeat_with(|| whole_number(&mut random))
            .take(expected.len())
            .collect();
        assert_eq!(found, expected, "{} {:?}", stream.seed, stream.purpose);
    }
}

#[test]
fn a_roll_takes_one_number_and_gives_every_choice_an_equal_part_of_it() {
    let start = || SeededRandom::new(Seed::from(7), Purpose::Battle);
    let (mut random, mut plain) = (start(), start());
    for _ in 0..40 {
        // This is the rule for a roll from `docs/rules.md`, worked out again. A number of 32 bits,
        // divided by 2^32, is a part between 0 and 1. That part of the number of choices, rounded
        // down, is the roll. With 100 choices, 2^31 gives 50. Shifting by 32 bits is the division.
        for (low, high) in [(1_i32, 100_i32), (-20, 79), (7, 7), (0, 2)] {
            let choices = u64::from(high.abs_diff(low)) + 1;
            let part = (u64::from(whole_number(&mut plain)) * choices) >> 32;
            assert_eq!(
                random.roll(low, high).abs_diff(low),
                u32::try_from(part).unwrap_or(0)
            );
        }
    }
    // When the second number is lower, the answer is the first one, whatever comes up.
    for _ in 0..40 {
        assert_eq!(random.roll(3, -5), 3);
        assert_eq!(random.roll(i32::MAX, i32::MIN), i32::MAX);
    }
}

#[test]
fn a_bad_text_is_not_a_seed() {
    let bad = facts().bad_seeds;
    assert!(bad.len() > 20);
    for text in bad {
        assert_eq!(text.parse::<Seed>(), Err(BadSeedError), "{text:?}");
        assert_eq!(serde_json::from_value::<Seed>(text.into()).ok(), None);
    }
    // In JSON, a seed is a text and never a number.
    assert_eq!(serde_json::from_str::<Seed>("1").ok(), None);
}

#[test]
fn debug_does_not_show_the_seed() {
    // Whoever knows the seed knows every roll to come. The text of a crash can reach a player, and
    // it can have in it what `Debug` prints.
    let bytes = *b"Nobody who plays may know this.\xFF";
    let seed = Seed::from(bytes);
    assert_eq!(format!("{seed:?}"), "Seed(hidden)");
    for purpose in [Purpose::Map, Purpose::Battle] {
        let random = format!("{:?}", SeededRandom::new(seed, purpose));
        assert_eq!(random, "SeededRandom(hidden)");
    }
    let mut setup = setup(
        field(12, 12, Vec::new()),
        vec![soldier(1, at(1, 1)), alien(2, at(9, 9))],
    );
    setup.seed = seed;
    let battle = Battle::new(setup);
    assert!(battle.is_ok());
    let text = format!("{battle:?}");
    assert!(text.contains("Seed(hidden)") && text.contains("SeededRandom(hidden)"));
    // This is how `Debug` would show the bytes if nobody hid them: `78, 111, 98, ...`.
    let as_a_list = format!("{bytes:?}");
    assert!(
        !text.contains(&seed.to_string()) && !text.contains(as_a_list.trim_matches(['[', ']']))
    );
}

// Proptest makes random input. `maps.rs` says how it works. A seed has 256 bits, so 77 digits
// always fit and some numbers with 78 do not.
proptest! {
    #[test]
    fn every_seed_has_one_text(text in "0|[1-9][0-9]{0,76}", small: u32) {
        let seed: Seed = text.parse()?;
        prop_assert_eq!(seed.to_string(), &*text);
        let json = serde_json::to_string(&seed)?;
        prop_assert_eq!(&json, &format!("\"{text}\""));
        prop_assert_eq!(serde_json::from_str::<Seed>(&json)?, seed);
        prop_assert_eq!(Seed::from(small).to_string(), small.to_string());
        prop_assert_eq!(small.to_string().parse(), Ok(Seed::from(small)));
    }
}
