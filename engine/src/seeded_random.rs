//! The one source of chance in a battle.
//!
//! This is `ChaCha20` as in RFC 8439: <https://www.rfc-editor.org/rfc/rfc8439>. The bytes of the seed
//! are the key, the lowest one first, and the nonce says what the numbers are for.

#![expect(
    clippy::little_endian_bytes,
    reason = "RFC 8439 has the lowest byte first"
)]

use std::array;
#[cfg(feature = "loaded-dice")]
use std::collections::VecDeque;
use std::fmt;

use serde::Deserialize;

use crate::seed::Seed;

/// What random numbers are for. The same seed gives other numbers for each of these.
#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq)]
#[serde(rename_all = "snake_case")]
pub enum Purpose {
    Map,
    Battle,
}

impl Purpose {
    /// Return the nonce, which is short for "number used once". It goes into every block of random
    /// numbers beside the seed, and another nonce gives completely other numbers. So the rolls of a
    /// battle have nothing to do with those that made its map, and whoever sees the map learns
    /// nothing about them.
    const fn nonce(self) -> [u8; 12] {
        match self {
            Self::Map => *b"map\0\0\0\0\0\0\0\0\0",
            Self::Battle => *b"battle\0\0\0\0\0\0",
        }
    }
}

/// Return the 16 numbers of one block, for a key, a counter and a nonce as in RFC 8439.
#[must_use]
pub fn block(key: &[u8; 32], counter: u32, nonce: &[u8; 12]) -> [u32; 16] {
    // ChaCha20 stirs its input until nobody can work back from the numbers to the key, which is our
    // seed. Usually it encrypts messages. We take the numbers as they come, because somebody who
    // knows the seed knows every roll to come. `docs/adr/0008-secret-seeds-and-chacha20.md` has the
    // reasons, also for having it here instead of using a crate.
    //
    // The input is 64 bytes, or 16 numbers of 32 bits: a text that is always the same (4 numbers),
    // the key (8), the counter (1) and the nonce (3). Think of them as a table with 4 rows of 4.
    // Each block has another counter, and so other numbers.
    let mut start = [0; 16];
    let counter = counter.to_le_bytes();
    let parts = [b"expand 32-byte k", key.as_slice(), &counter, nonce].concat();
    for (number, bytes) in start.iter_mut().zip(parts.as_chunks().0) {
        *number = u32::from_le_bytes(*bytes);
    }
    let mut s = start;
    // Each time around, this mixes the four columns of the table, and then its four diagonals, so
    // that every number soon depends on all others. These are 2 of the 20 rounds that give ChaCha20
    // its name.
    for _ in 0..10 {
        [s[0], s[4], s[8], s[12]] = mix([s[0], s[4], s[8], s[12]]);
        [s[1], s[5], s[9], s[13]] = mix([s[1], s[5], s[9], s[13]]);
        [s[2], s[6], s[10], s[14]] = mix([s[2], s[6], s[10], s[14]]);
        [s[3], s[7], s[11], s[15]] = mix([s[3], s[7], s[11], s[15]]);
        [s[0], s[5], s[10], s[15]] = mix([s[0], s[5], s[10], s[15]]);
        [s[1], s[6], s[11], s[12]] = mix([s[1], s[6], s[11], s[12]]);
        [s[2], s[7], s[8], s[13]] = mix([s[2], s[7], s[8], s[13]]);
        [s[3], s[4], s[9], s[14]] = mix([s[3], s[4], s[9], s[14]]);
    }
    // Every step above could be done backwards. Adding the input to the result prevents that,
    // because nobody knows all of the input.
    for (number, first) in s.iter_mut().zip(start) {
        *number = number.wrapping_add(first);
    }
    s
}

/// Mix four numbers. RFC 8439 calls this the quarter round, and all of it comes from there, also
/// how far each number is rotated.
///
/// `wrapping_add` drops what does not fit into 32 bits. Here that is wanted. A plain `+` would stop
/// the program, because we have overflow checks on.
const fn mix([mut a, mut b, mut c, mut d]: [u32; 4]) -> [u32; 4] {
    a = a.wrapping_add(b);
    d = (d ^ a).rotate_left(16);
    c = c.wrapping_add(d);
    b = (b ^ c).rotate_left(12);
    a = a.wrapping_add(b);
    d = (d ^ a).rotate_left(8);
    c = c.wrapping_add(d);
    b = (b ^ c).rotate_left(7);
    [a, b, c, d]
}

/// Rolls that are the same for the same seed and purpose. A clone goes on where the original was.
///
/// `Debug` shows nothing of it, because the text of a crash can reach a player.
#[derive(Clone)]
pub struct SeededRandom {
    seed: Seed,
    purpose: Purpose,
    /// What is left of the current block.
    numbers: array::IntoIter<u32, 16>,
    /// The counter of the next block. `ChaCha20` has 32 bits for it. This has more, so that it can
    /// also say that the last block is used up.
    next_block: u64,
    #[cfg(feature = "loaded-dice")]
    loaded: Option<VecDeque<i32>>,
}

impl fmt::Debug for SeededRandom {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str("SeededRandom(hidden)")
    }
}

impl SeededRandom {
    #[must_use]
    pub fn new(seed: Seed, purpose: Purpose) -> Self {
        Self {
            seed,
            purpose,
            numbers: block(&seed.bytes(), 0, &purpose.nonce()).into_iter(),
            next_block: 1,
            #[cfg(feature = "loaded-dice")]
            loaded: None,
        }
    }

    /// Make dice that roll these numbers, one after the other. This is for tests.
    #[cfg(feature = "loaded-dice")]
    #[must_use]
    pub fn loaded(rolls: Vec<i32>) -> Self {
        Self {
            loaded: Some(rolls.into()),
            ..Self::new(Seed::from(0), Purpose::Battle)
        }
    }

    /// Return how many of the rolls that a test asked for did not come up yet.
    #[cfg(feature = "loaded-dice")]
    #[must_use]
    pub fn rolls_left(&self) -> usize {
        self.loaded.as_ref().map_or(0, VecDeque::len)
    }

    #[expect(clippy::expect_used, reason = "The numbers MUST NOT start over")]
    fn next(&mut self) -> u32 {
        loop {
            if let Some(number) = self.numbers.next() {
                return number;
            }
            let counter = u32::try_from(self.next_block).expect("The random numbers are used up.");
            self.numbers = block(&self.seed.bytes(), counter, &self.purpose.nonce()).into_iter();
            self.next_block += 1;
        }
    }

    /// Return a whole number from low to high, including both ends.
    ///
    /// This takes one number even when both ends are the same.
    ///
    /// # Panics
    ///
    /// Panics when high is below low, because there is nothing to roll then.
    ///
    /// After 2^36 rolls there are no numbers left. No battle comes near that. The loaded dice of a
    /// test also panic when the next roll is not possible or missing.
    #[expect(
        clippy::expect_used,
        reason = "What is chosen is less than the number of choices"
    )]
    pub fn roll(&mut self, low: i32, high: i32) -> i32 {
        assert!(low <= high, "Nobody can roll from {low} to {high}.");
        #[cfg(feature = "loaded-dice")]
        if let Some(rolls) = &mut self.loaded {
            let roll = rolls.pop_front();
            assert!(
                roll.is_some_and(|roll| (low..=high).contains(&roll)),
                "A roll from {low} to {high} cannot be {roll:?}."
            );
            return roll.unwrap_or(low);
        }
        // Think of the random number as a fraction: divided by 2^32, it is from 0 to just below 1.
        // Times the number of choices and rounded down, that picks one of them. `>> 32` divides by
        // 2^32 and rounds down, and comes last, so there is no fraction on the way. For a roll from
        // 1 to 100, the number 2^31, which is one half, gives 1 + 50 = 51.
        let choices = u64::from(high.abs_diff(low)) + 1;
        let chosen = (u64::from(self.next()) * choices) >> 32;
        i64::from(low)
            .checked_add_unsigned(chosen)
            .and_then(|roll| i32::try_from(roll).ok())
            .expect("A roll came out higher than its highest number.")
    }
}

#[cfg(test)]
mod tests {
    use std::iter::repeat_with;

    use super::{Purpose, Seed, SeededRandom};

    #[test]
    #[should_panic(expected = "The random numbers are used up.")]
    fn the_numbers_never_start_over() {
        let mut random = SeededRandom::new(Seed::from(1), Purpose::Battle);
        // The first 16 numbers come from the first block, and the next 16 from the last one.
        random.next_block = u32::MAX.into();
        let numbers: Vec<u32> = repeat_with(|| random.next()).take(32).collect();
        assert_eq!(numbers.get(16), Some(&0x8EA3_8377));
        random.next();
    }
}
