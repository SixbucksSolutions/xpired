//! `ChaCha20` and its seeds, with the same facts as `tests/test_dice.py`.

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

/// One block as RFC 8439 shows it.
#[derive(Deserialize)]
struct Published {
    key: String,
    counter: u32,
    nonce: String,
    block: String,
}

/// What a generator gives, starting with some block.
#[derive(Deserialize)]
struct Stream {
    seed: Seed,
    purpose: Purpose,
    first_block: u32,
    numbers: String,
}

fn facts() -> Facts {
    serde_json::from_str(include_str!("../../../tests/dice.json"))
        .unwrap_or_else(|error| unreachable!("{error}"))
}

fn bytes<const COUNT: usize>(digits: &str) -> [u8; COUNT] {
    array::from_fn(|at| {
        let pair = digits.get(2 * at..2 * at + 2).unwrap_or_default();
        u8::from_str_radix(pair, 16).unwrap_or_else(|error| unreachable!("{pair:?}: {error}"))
    })
}

/// Read numbers that are written with their lowest byte first.
fn numbers(digits: &str) -> Vec<u32> {
    let number = |at| {
        let four: [u8; 4] = bytes(digits.get(at..).unwrap_or_default());
        four.iter()
            .rev()
            .fold(0, |all, &byte| (all << 8) | u32::from(byte))
    };
    (0..digits.len()).step_by(8).map(number).collect()
}

/// The widest roll shows every bit of a number.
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
        // Only the unit test of the module can start in the middle.
        if stream.first_block > 0 {
            continue;
        }
        let expected = numbers(&stream.numbers);
        assert!(expected.len() > 16, "This has to reach the second block");
        let mut random = SeededRandom::new(stream.seed, stream.purpose);
        let found: Vec<u32> = repeat_with(|| whole_number(&mut random))
            .take(expected.len())
            .collect();
        assert_eq!(found, expected, "{} {:?}", stream.seed, stream.purpose);
    }
}

#[test]
fn a_clone_goes_on_where_the_original_was() {
    let start = || SeededRandom::new(Seed::from(7), Purpose::Battle);
    let mut whole = start();
    let expected: Vec<u32> = repeat_with(|| whole_number(&mut whole)).take(80).collect();
    let mut original = start();
    for at in 0..40 {
        let mut clone = original.clone();
        let found: Vec<u32> = repeat_with(|| whole_number(&mut clone)).take(40).collect();
        assert_eq!(found, expected[at..at + 40]);
        assert_eq!(whole_number(&mut original), expected[at]);
    }
}

#[test]
fn a_roll_without_a_choice_gives_the_lowest_number() {
    let mut random = SeededRandom::new(Seed::from(7), Purpose::Map);
    assert_eq!(random.roll(3, 3), 3);
    assert_eq!(random.roll(3, -5), 3);
    assert_eq!(random.roll(i32::MAX, i32::MIN), i32::MAX);
}

#[test]
fn neighboring_seeds_roll_every_number_about_equally_often() {
    for purpose in [Purpose::Map, Purpose::Battle] {
        for (low, high) in [(1, 100), (2, 4), (7, 7)] {
            let mut counts = vec![0_u32; (low..=high).count()];
            for seed in 0..3_000 {
                let mut random = SeededRandom::new(Seed::from(seed), purpose);
                for _ in 0..20 {
                    let roll = random.roll(low, high);
                    counts[(low..roll).count()] += 1;
                }
            }
            let average = counts.iter().sum::<u32>() / u32::try_from(counts.len()).unwrap_or(1);
            let fine = average * 4 / 5..average * 6 / 5;
            assert!(
                counts.iter().all(|count| fine.contains(count)),
                "{counts:?}"
            );
        }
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
    // A number is not a text.
    assert_eq!(serde_json::from_str::<Seed>("1").ok(), None);
}

/// Everything about a crash can reach a player, and that includes what `Debug` shows.
#[test]
fn debug_does_not_show_the_seed() {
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
    let as_a_list = format!("{bytes:?}");
    assert!(
        !text.contains(&seed.to_string()) && !text.contains(as_a_list.trim_matches(['[', ']']))
    );
}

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
