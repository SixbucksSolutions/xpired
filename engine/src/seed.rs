//! The number that decides everything about a battle that nobody orders: the map and the dice.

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
