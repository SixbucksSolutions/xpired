//! Checksums, all of them SHA2-256.
//!
//! A checksum is a short text that comes out differently when even one byte is different.

use serde::{Deserialize, Serialize};
use sha2::{Digest as _, Sha256};

/// The checksum of some bytes, with the name of its algorithm.
#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Checksum {
    algo: Algo,
    value: Value,
}

/// There is only one, so reading a checksum with the name of any other algorithm is an error.
#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
enum Algo {
    #[serde(rename = "sha2-256")]
    Sha2With256Bits,
}

/// The 32 bytes of a checksum. In JSON they are 64 hexadecimal digits, two for each byte.
#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(try_from = "String", into = "String")]
struct Value([u8; 32]);

impl TryFrom<String> for Value {
    type Error = &'static str;

    fn try_from(text: String) -> Result<Self, Self::Error> {
        let mut bytes = [0; 32];
        // This reads whatever it gets, and takes a 0 for everything that makes no sense. Then it
        // writes the bytes out again and compares. Only a text in the one right form comes out as
        // it went in, so one comparison finds a wrong length, capitals, and "+3", which
        // `from_str_radix` accepts as a 3.
        for (byte, digits) in bytes.iter_mut().zip(text.as_bytes().chunks(2)) {
            let digits = str::from_utf8(digits).unwrap_or_default();
            *byte = u8::from_str_radix(digits, 16).unwrap_or_default();
        }
        let value = Self(bytes);
        if String::from(value) == text {
            Ok(value)
        } else {
            Err("a checksum has 64 hexadecimal digits in lower case")
        }
    }
}

impl From<Value> for String {
    fn from(value: Value) -> Self {
        const DIGITS: [char; 16] = [
            '0', '1', '2', '3', '4', '5', '6', '7', '8', '9', 'a', 'b', 'c', 'd', 'e', 'f',
        ];
        let digit = |half: u8| DIGITS.get(usize::from(half)).copied().unwrap_or_default();
        let bytes = value.0.iter();
        // One hexadecimal digit stands for 4 bits. `byte >> 4` is the upper half of the byte, and
        // `byte & 15` the lower one: 0xe3 gives 14 and 3, which are written "e3".
        bytes
            .flat_map(|byte| [digit(byte >> 4), digit(byte & 15)])
            .collect()
    }
}

impl Checksum {
    /// Work out the checksum of some bytes. `sha256sum` gives the same digits.
    #[must_use]
    pub fn of(bytes: &[u8]) -> Self {
        let mut hasher = Hasher::default();
        hasher.add(bytes);
        hasher.checksum()
    }

    /// Return the checksum as 64 hexadecimal digits in lower case, as it is in the files.
    #[must_use]
    pub fn digits(self) -> String {
        self.value.into()
    }
}

/// Works out a checksum piece by piece, so that nobody has to keep all of the text until the end.
#[derive(Clone, Debug, Default)]
pub(crate) struct Hasher(Sha256);

impl Hasher {
    pub(crate) fn add(&mut self, bytes: &[u8]) {
        self.0.update(bytes);
    }

    /// Return the checksum of everything added so far. More can be added after that.
    pub(crate) fn checksum(&self) -> Checksum {
        Checksum {
            algo: Algo::Sha2With256Bits,
            // `finalize` uses the hasher up, so this finishes a copy.
            value: Value(self.0.clone().finalize().into()),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::Checksum;

    #[test]
    fn checksums_are_those_of_other_programs() {
        let known = [
            (
                "",
                "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
            ),
            (
                "Xpired\n",
                "2a550eab8b26b4bfe95516bd993f4a9da61a44368cdcf87d5c87fe10e914386a",
            ),
        ];
        for (text, digits) in known {
            assert_eq!(Checksum::of(text.as_bytes()).digits(), digits);
        }
    }

    #[test]
    fn only_one_way_to_write_a_checksum_is_accepted() {
        let right = serde_json::to_string(&Checksum::of(b"")).unwrap_or_default();
        let read = |text: &str| serde_json::from_str::<Checksum>(text).ok();
        assert_eq!(read(&right), Some(Checksum::of(b"")));
        let wrong = [
            right.replace("sha2-256", "sha3-256"),
            right.replace("sha2-256", "SHA2-256"),
            right.replace("e3b0", "E3B0"),
            right.replace("e3b0", "e3b"),
            right.replace("e3b0", "e3b00"),
            right.replace("e3b0", "+3b0"),
            right.replace("e3b0", "\u{e9}3b"),
            right.replace("\"algo\"", "\"more\":1,\"algo\""),
        ];
        for text in wrong {
            assert_eq!(read(&text), None, "{text}");
        }
    }
}
