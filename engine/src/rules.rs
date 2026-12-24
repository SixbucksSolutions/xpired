//! The set of rules that a battle starts with, and keeps until its end.
//!
//! They could be constants, which would be simpler. But then an update of the game would change the
//! battles that somebody has begun. `docs/adr/0006-old-saves-keep-working.md` has the whole reason.

use serde::{Deserialize, Serialize};

use crate::errors::{BadMapError, check};
use crate::map_data::UNBREAKABLE;

// These limits are far beyond any battle we want. A sum that does not fit into its type stops the
// sim engine with a panic. With these limits, all later sums fit.
pub(crate) const HIGHEST_COST: u32 = 1_000;
pub(crate) const GREATEST_HEIGHT: i32 = 10_000;
pub(crate) const HIGHEST_CHANCE: i32 = 1_000;
pub(crate) const HIGHEST_HP: i32 = 1_000_000;

/// A versioned set of rules. Everything in it is the same for the whole battle.
///
/// This says what each number means, and `docs/rules.md` has the rules that use them.
/// [`usual_rules`](crate::scenario::usual_rules) returns the set that a new battle starts with.
///
/// Chances are in percent, and distances in tiles. Heights are on the scale of
/// [`STOREY`](crate::map_data::STOREY), and a tile that slopes is as high as its middle.
#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Rules {
    /// A name for people. It goes up when anything about the balance changes, weapons and obstacles
    /// included. No rule and no bot reads it.
    pub version: u32,

    /// How many actions each unit gets in a turn.
    pub actions_per_turn: u32,

    /// The distance at which a weapon's `near` and `far` change nothing. The distance between two
    /// tiles is rounded down before it is compared with this.
    pub close_range: i32,
    /// Is added to the chance to hit from a tile that is at least `bonus_height` above the
    /// target's.
    pub height_bonus: i32,
    pub bonus_height: i32,
    /// How much of the chance to hit is left for a shot on overwatch, in percent. The result is
    /// rounded down.
    pub reaction_percent: i32,
    /// No chance to hit is lower than this, or higher than `highest_chance`.
    pub lowest_chance: i32,
    pub highest_chance: i32,

    /// Is added to the chance of a critical hit on somebody who is flanked.
    pub flank_critical_bonus: i32,
    /// What a critical hit takes from the target's health on top of the usual damage.
    pub critical_damage: i32,

    /// What low cover from the ground or from rubble takes off the chance to hit. Somebody with
    /// less cover than this is flanked.
    pub low_cover: i32,
    /// What high cover from the ground takes off the chance to hit.
    pub high_cover: i32,
    /// How much higher the ground beside somebody has to be to give high cover. If it is lower than
    /// that, but more than `easy_step` higher, it gives low cover.
    pub cliff_height: i32,

    /// What a step to the north, east, south or west costs. The ground can add to this and to the
    /// next two. All steps of one move together cost at most the unit's `speed`.
    pub step_cost: u32,
    /// What a step to one of the other four tiles around costs.
    pub diagonal_cost: u32,
    /// Takes the place of `step_cost` over something that people can cross, such as a low wall or a
    /// closed door, and also up or down more than `easy_step`.
    pub vault_cost: u32,
    /// Two tiles count as level where their surfaces are at most this far apart.
    pub easy_step: i32,
    /// The most that two surfaces can be apart for somebody to get from one to the other without a
    /// ladder or stairs. With an obstacle between them, it is `easy_step`.
    pub highest_step: i32,

    /// How far everybody's eyes are above the middle of their tile.
    pub eye_height: i32,
    /// How far up something beside somebody has to block sight before they can lean out and look
    /// around it.
    pub lean_height: i32,
    /// How far up a wall that is all glass reaches. A shot or a grenade that goes through it there
    /// breaks it.
    pub glass_height: i32,

    /// How high a grenade gets when it flies in an arc, counted from the higher one of the two
    /// tiles where it starts and lands.
    pub throw_height: i32,
    /// An explosion reaches only tiles that are less than this much higher or lower than its own.
    pub blast_height: i32,
    /// What a fall of `fall_height` takes from somebody's health. For any other fall, it is
    /// `fall_damage` times the height of the fall, divided by `fall_height` and rounded down.
    pub fall_damage: i32,
    pub fall_height: i32,
    /// What it takes from somebody's health when a floor or a roof comes down on them.
    pub collapse_damage: i32,
    /// How far up the rubble of a building blocks sight.
    pub rubble_height: i32,
    /// How much damage the rubble can take before it is gone.
    pub rubble_hp: i32,
    /// What it takes to damage the rubble: [`ANYTHING`](crate::map_data::ANYTHING),
    /// [`EXPLOSIONS`](crate::map_data::EXPLOSIONS), or [`UNBREAKABLE`] when nothing can.
    pub rubble_toughness: i32,
}

pub(crate) fn check_rules(rules: &Rules) -> Result<(), BadMapError> {
    for (name, value, highest) in [
        ("version", rules.version, u32::MAX),
        ("actions_per_turn", rules.actions_per_turn, HIGHEST_COST),
        ("step_cost", rules.step_cost, HIGHEST_COST),
        ("diagonal_cost", rules.diagonal_cost, HIGHEST_COST),
        ("vault_cost", rules.vault_cost, HIGHEST_COST),
    ] {
        check((1..=highest).contains(&value), || {
            format!("The rules cannot have a {name} of {value}.")
        })?;
    }
    for (name, value, lowest, highest) in [
        ("close_range", rules.close_range, 0, HIGHEST_CHANCE),
        ("height_bonus", rules.height_bonus, 0, HIGHEST_CHANCE),
        ("bonus_height", rules.bonus_height, 1, GREATEST_HEIGHT),
        ("reaction_percent", rules.reaction_percent, 0, 100),
        ("highest_chance", rules.highest_chance, 1, 100),
        (
            "lowest_chance",
            rules.lowest_chance,
            0,
            rules.highest_chance,
        ),
        (
            "flank_critical_bonus",
            rules.flank_critical_bonus,
            0,
            HIGHEST_CHANCE,
        ),
        ("critical_damage", rules.critical_damage, 0, HIGHEST_HP),
        ("high_cover", rules.high_cover, 1, HIGHEST_CHANCE),
        ("low_cover", rules.low_cover, 1, rules.high_cover),
        ("easy_step", rules.easy_step, 0, GREATEST_HEIGHT),
        (
            "highest_step",
            rules.highest_step,
            rules.easy_step.max(1),
            GREATEST_HEIGHT,
        ),
        (
            "cliff_height",
            rules.cliff_height,
            rules.easy_step.max(1),
            GREATEST_HEIGHT,
        ),
        ("eye_height", rules.eye_height, 1, GREATEST_HEIGHT),
        ("lean_height", rules.lean_height, 1, GREATEST_HEIGHT),
        ("glass_height", rules.glass_height, 1, GREATEST_HEIGHT),
        (
            "throw_height",
            rules.throw_height,
            rules.eye_height,
            GREATEST_HEIGHT,
        ),
        ("blast_height", rules.blast_height, 1, GREATEST_HEIGHT),
        ("fall_damage", rules.fall_damage, 0, HIGHEST_CHANCE),
        ("fall_height", rules.fall_height, 1, GREATEST_HEIGHT),
        ("collapse_damage", rules.collapse_damage, 0, HIGHEST_HP),
        ("rubble_height", rules.rubble_height, 1, GREATEST_HEIGHT),
        ("rubble_hp", rules.rubble_hp, 1, HIGHEST_HP),
        ("rubble_toughness", rules.rubble_toughness, 0, UNBREAKABLE),
    ] {
        check((lowest..=highest).contains(&value), || {
            format!(
                "The rules cannot have a {name} of {value}. It has to be from {lowest} to {highest}."
            )
        })?;
    }
    Ok(())
}
