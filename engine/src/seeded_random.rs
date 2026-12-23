//! The one source of chance in a battle.
//!
//! This is `SplitMix64`, a small published generator: <https://prng.di.unimi.it/splitmix64.c>.

#[cfg(feature = "loaded-dice")]
use std::collections::VecDeque;

/// Rolls that are the same for the same seed.
#[derive(Clone, Debug)]
#[cfg_attr(
    not(feature = "loaded-dice"),
    expect(
        missing_copy_implementations,
        reason = "A copy made by accident would roll the same numbers again"
    )
)]
pub struct SeededRandom {
    state: u64,
    /// What a test wants to come up next.
    #[cfg(feature = "loaded-dice")]
    loaded: Option<VecDeque<i32>>,
}

impl SeededRandom {
    #[must_use]
    pub fn new(seed: u32) -> Self {
        Self {
            state: seed.into(),
            #[cfg(feature = "loaded-dice")]
            loaded: None,
        }
    }

    /// Make dice that roll these numbers, one after the other. This is for tests.
    #[cfg(feature = "loaded-dice")]
    #[must_use]
    pub fn loaded(rolls: Vec<i32>) -> Self {
        Self {
            state: 0,
            loaded: Some(rolls.into()),
        }
    }

    /// Return how many of the rolls that a test asked for did not come up yet.
    #[cfg(feature = "loaded-dice")]
    #[must_use]
    pub fn rolls_left(&self) -> usize {
        self.loaded.as_ref().map_or(0, VecDeque::len)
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
    ///
    /// # Panics
    ///
    /// Only the loaded dice of a test can panic, when the next roll is not possible or missing.
    pub fn roll(&mut self, low: i32, high: i32) -> i32 {
        #[cfg(feature = "loaded-dice")]
        if let Some(rolls) = &mut self.loaded {
            let roll = rolls.pop_front();
            assert!(
                roll.is_some_and(|roll| (low..=high).contains(&roll)),
                "A roll from {low} to {high} cannot be {roll:?}."
            );
            return roll.unwrap_or(low);
        }
        let choices = u64::from(high.max(low).abs_diff(low)) + 1;
        let chosen = ((self.next() >> 32) * choices) >> 32;
        // It is less than the number of choices, so it always fits.
        low.saturating_add_unsigned(u32::try_from(chosen).unwrap_or(0))
    }
}
