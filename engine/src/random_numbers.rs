//! Random numbers that are the same for the same seed, in every language.
//!
//! This is `ChaCha20` as in RFC 8439: <https://www.rfc-editor.org/rfc/rfc8439>. The blocks come from
//! a library, and `src/xpired/random_numbers.py` is written by hand, so that each of them checks the
//! other. Nothing uses it yet: a battle still gets its rolls from [`crate::seeded_random`].

#![expect(
    clippy::little_endian_bytes,
    reason = "The lowest byte comes first in a seed and in RFC 8439"
)]

use std::array;
use std::fmt;
use std::str::FromStr;

use chacha20::cipher::{KeyIvInit as _, StreamCipherCore as _};
use chacha20::variants::Ietf;
use chacha20::{ChaChaCore, R20};
use serde::de::Error as _;
use serde::{Deserialize, Deserializer, Serialize, Serializer};

use crate::errors::BadSeedError;

/// A whole number from 0 to 2^256 - 1, with its lowest byte first.
///
/// As text it has nothing but the digits 0 to 9, and there is exactly one way to write each.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct Seed([u8; 32]);

impl From<u32> for Seed {
    fn from(number: u32) -> Self {
        let mut bytes = [0; 32];
        for (byte, value) in bytes.iter_mut().zip(number.to_le_bytes()) {
            *byte = value;
        }
        Self(bytes)
    }
}

impl FromStr for Seed {
    type Err = BadSeedError;

    fn from_str(text: &str) -> Result<Self, Self::Err> {
        if text.is_empty() || (text.starts_with('0') && text != "0") {
            return Err(BadSeedError);
        }
        let mut bytes = [0; 32];
        for digit in text.bytes() {
            if !digit.is_ascii_digit() {
                return Err(BadSeedError);
            }
            // Multiply by ten and add the digit, one byte after the other.
            let mut carry = digit - b'0';
            for byte in &mut bytes {
                [*byte, carry] = (u16::from(*byte) * 10 + u16::from(carry)).to_le_bytes();
            }
            if carry > 0 {
                return Err(BadSeedError);
            }
        }
        Ok(Self(bytes))
    }
}

impl fmt::Display for Seed {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        let mut rest = self.0;
        let mut digits = Vec::new();
        while digits.is_empty() || rest != [0; 32] {
            // Divide by ten, one byte after the other. What is left over is the next digit.
            let mut left = 0;
            for byte in rest.iter_mut().rev() {
                let part = u16::from_le_bytes([*byte, left]);
                [*byte, _] = (part / 10).to_le_bytes();
                [left, _] = (part % 10).to_le_bytes();
            }
            digits.push(char::from(b'0' + left));
        }
        f.write_str(&digits.iter().rev().collect::<String>())
    }
}

impl Serialize for Seed {
    fn serialize<S>(&self, serializer: S) -> Result<S::Ok, S::Error>
    where
        S: Serializer,
    {
        serializer.collect_str(self)
    }
}

impl<'de> Deserialize<'de> for Seed {
    fn deserialize<D>(deserializer: D) -> Result<Self, D::Error>
    where
        D: Deserializer<'de>,
    {
        String::deserialize(deserializer)?
            .parse()
            .map_err(D::Error::custom)
    }
}

/// What random numbers are for. The same seed gives other numbers for each of these.
#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq)]
#[serde(rename_all = "snake_case")]
pub enum Purpose {
    Map,
    Battle,
}

impl Purpose {
    const fn nonce(self) -> [u8; 12] {
        match self {
            Self::Map => *b"map\0\0\0\0\0\0\0\0\0",
            Self::Battle => *b"battle\0\0\0\0\0\0",
        }
    }
}

/// Return the 16 numbers of one block.
#[must_use]
pub fn block(key: &[u8; 32], counter: u32, nonce: &[u8; 12]) -> [u32; 16] {
    let mut core = ChaChaCore::<R20, Ietf>::new(key.into(), nonce.into());
    core.set_block_pos(counter);
    let mut bytes = [0; 64];
    core.write_keystream_block((&mut bytes).into());
    let mut numbers = [0; 16];
    for (number, four) in numbers.iter_mut().zip(bytes.as_chunks().0) {
        *number = u32::from_le_bytes(*four);
    }
    numbers
}

/// Rolls that are the same for the same seed and purpose. A clone goes on where the original was.
#[derive(Clone, Debug)]
pub struct RandomNumbers {
    seed: Seed,
    purpose: Purpose,
    /// What is left of the current block.
    numbers: array::IntoIter<u32, 16>,
    /// The counter has 32 bits, so there is room here for the end of it.
    next_block: u64,
}

impl RandomNumbers {
    #[must_use]
    pub fn new(seed: Seed, purpose: Purpose) -> Self {
        Self {
            seed,
            purpose,
            numbers: block(&seed.0, 0, &purpose.nonce()).into_iter(),
            next_block: 1,
        }
    }

    #[expect(clippy::expect_used, reason = "The numbers MUST NOT start over")]
    fn next(&mut self) -> u32 {
        loop {
            if let Some(number) = self.numbers.next() {
                return number;
            }
            let counter = u32::try_from(self.next_block).expect("The random numbers are used up.");
            self.numbers = block(&self.seed.0, counter, &self.purpose.nonce()).into_iter();
            self.next_block += 1;
        }
    }

    /// Return a whole number from low to high, including both ends.
    ///
    /// When high is below low, there is nothing to choose from and the answer is low.
    ///
    /// # Panics
    ///
    /// After 2^36 rolls there are no numbers left. No battle comes near that.
    pub fn roll(&mut self, low: i32, high: i32) -> i32 {
        let choices = u64::from(high.max(low).abs_diff(low)) + 1;
        let chosen = (u64::from(self.next()) * choices) >> 32;
        // It is less than the number of choices, so it always fits.
        low.saturating_add_unsigned(u32::try_from(chosen).unwrap_or(0))
    }
}

#[cfg(test)]
mod tests {
    use std::iter::repeat_with;

    use super::{Purpose, RandomNumbers, Seed};

    #[test]
    #[should_panic(expected = "The random numbers are used up.")]
    fn the_numbers_never_start_over() {
        let mut random = RandomNumbers::new(Seed::from(1), Purpose::Battle);
        random.next_block = u32::MAX.into();
        // The first 16 numbers come from the first block, and the next 16 from the last one.
        let numbers: Vec<u32> = repeat_with(|| random.next()).take(32).collect();
        assert_eq!(numbers.get(16), Some(&0x8EA3_8377));
        random.next();
    }
}
