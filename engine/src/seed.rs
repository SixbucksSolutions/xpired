//! The number that decides everything about a battle that nobody orders: the map and the dice.
//!
//! Whoever knows it knows every roll to come, so the game tells it to nobody, not even after the battle.
//! `docs/adr/0008-secret-seeds-and-chacha20.md` says how a seed can get out, and why it is so long.

#![expect(
    clippy::little_endian_bytes,
    reason = "The lowest byte of a seed comes first"
)]

use std::fmt;
use std::str::FromStr;

use serde::de::Error as _;
use serde::{Deserialize, Deserializer, Serialize, Serializer};

use crate::errors::BadSeedError;

/// A whole number from 0 to 2^256 - 1.
///
/// As text, and in JSON, it has nothing but the digits 0 to 9, without a 0 in front. JSON has it in
/// quotes, because many programs round a number that long. As 32 bytes, the lowest one comes first.
///
/// `Debug` does not show it, because the text of a crash can reach a player.
#[derive(Clone, Copy, Eq, PartialEq)]
pub struct Seed([u8; 32]);

impl Seed {
    pub(crate) const fn bytes(self) -> [u8; 32] {
        self.0
    }
}

impl From<[u8; 32]> for Seed {
    fn from(bytes: [u8; 32]) -> Self {
        Self(bytes)
    }
}

impl From<u32> for Seed {
    fn from(number: u32) -> Self {
        let mut bytes = [0; 32];
        for (byte, value) in bytes.iter_mut().zip(number.to_le_bytes()) {
            *byte = value;
        }
        Self(bytes)
    }
}

impl fmt::Debug for Seed {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str("Seed(hidden)")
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
            // No number in Rust has 256 bits, so this multiplies by ten and adds the digit as
            // people do on paper, from the lowest place up. Only that each place is a byte, and
            // counts to 256 and not to 10. What does not fit into a byte is carried to the next
            // one.
            //
            // For "300", the lowest byte is 30 before the last digit. 30 * 10 + 0 is 300, which is
            // 44 and one times 256. `to_le_bytes` splits it like that: 44 stays, and 1 is carried.
            let mut carry = digit - b'0';
            for byte in &mut bytes {
                [*byte, carry] = (u16::from(*byte) * 10 + u16::from(carry)).to_le_bytes();
            }
            // Something is left after the highest byte, so the number is 2^256 or more.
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
            // This divides by ten as people do on paper, from the highest byte down. What is left
            // over at each byte goes on to the next one, where it counts 256 times as much. What is
            // left at the end is the last digit, so the digits come out in the wrong order, and are
            // turned around below.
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
        // Usually, an error of the JSON library says what it found. A seed without its quotes is a
        // number, and then the error would name it. So this drops that error and has its own.
        let text = String::deserialize(deserializer).ok();
        let seed = text.and_then(|text| text.parse().ok());
        seed.ok_or_else(|| D::Error::custom(BadSeedError))
    }
}
