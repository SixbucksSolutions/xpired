//! The one source of chance in a battle.
//!
//! This is `SplitMix64`, a small published generator: <https://prng.di.unimi.it/splitmix64.c>.

/// Rolls that are the same for the same seed.
#[derive(Clone, Debug)]
#[expect(
    missing_copy_implementations,
    reason = "A copy made by accident would roll the same numbers again"
)]
pub struct Dice {
    state: u64,
}

impl Dice {
    #[must_use]
    pub fn new(seed: u32) -> Self {
        Self { state: seed.into() }
    }

    const fn next(&mut self) -> u64 {
        self.state = self.state.wrapping_add(0x9E37_79B9_7F4A_7C15);
        let mut mixed = self.state;
        mixed = (mixed ^ (mixed >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
        mixed = (mixed ^ (mixed >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
        mixed ^ (mixed >> 31)
    }

    /// Return a whole number from low to high, including both ends.
    ///
    /// When high is below low, there is nothing to choose from and the answer is low.
    pub fn roll(&mut self, low: i32, high: i32) -> i32 {
        let choices = u64::from(high.max(low).abs_diff(low)) + 1;
        let chosen = ((self.next() >> 32) * choices) >> 32;
        // It is less than the number of choices, so it always fits.
        low.saturating_add_unsigned(u32::try_from(chosen).unwrap_or(0))
    }
}
