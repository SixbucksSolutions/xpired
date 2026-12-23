//! The set of rules that a battle starts with, and keeps until its end.

use serde::{Deserialize, Serialize};

use crate::errors::{BadMapError, check};
use crate::map_data::{EXPLOSIONS, HIGH, HIGH_COVER, LOW, LOW_COVER, STOREY, UNBREAKABLE};

// These limits are far beyond any battle we want. They keep every sum in the engine inside its
// type.
pub(crate) const HIGHEST_COST: u32 = 1_000;
pub(crate) const GREATEST_HEIGHT: i32 = 10_000;
pub(crate) const HIGHEST_CHANCE: i32 = 1_000;
pub(crate) const HIGHEST_HP: i32 = 1_000_000;

/// A set of rules. Everything in it is the same for the whole battle.
///
/// `src/xpired/rules.py` explains every number. `version` is a name for people, and nothing here
/// decides anything by it.
#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Rules {
    pub version: u32,

    /// How many actions each unit gets in a turn.
    pub actions_per_turn: u32,

    /// The distance at which a weapon's `near` and `far` add nothing.
    pub close_range: i32,
    /// Is added to the chance to hit from at least `bonus_height` above the target.
    pub height_bonus: i32,
    pub bonus_height: i32,
    /// How much of the chance is left for a shot on overwatch.
    pub reaction_percent: i32,
    pub lowest_chance: i32,
    pub highest_chance: i32,

    /// Is added to the chance of a critical hit on somebody who is flanked.
    pub flank_critical_bonus: i32,
    /// What a critical hit adds to the damage.
    pub critical_damage: i32,

    pub low_cover: i32,
    pub high_cover: i32,
    /// How much higher the ground beside somebody has to be to give high cover.
    pub cliff_height: i32,

    /// What a step to the next tile costs.
    pub step_cost: u32,
    pub diagonal_cost: u32,
    /// Takes the place of `step_cost` over something people can cross, or up or down a high step.
    pub vault_cost: u32,
    /// Surfaces that meet within this height count as level.
    pub easy_step: i32,
    /// The most that two surfaces can be apart. Nobody gets across a higher step.
    pub highest_step: i32,

    /// How far everybody's eyes are above the middle of their tile.
    pub eye_height: i32,
    /// How far up something has to block sight for people to lean around it.
    pub lean_height: i32,
    /// How far up a wall that is all glass reaches.
    pub glass_height: i32,

    /// How high a grenade flies in an arc, counted from the higher one of its two tiles.
    pub throw_height: i32,
    /// An explosion reaches only tiles that are less than this much higher or lower.
    pub blast_height: i32,
    /// What somebody loses for each `fall_height` of a fall.
    pub fall_damage: i32,
    pub fall_height: i32,
    /// What somebody loses when a floor or a roof comes down on them.
    pub collapse_damage: i32,
    /// How far up the rubble of a building blocks sight.
    pub rubble_height: i32,
    pub rubble_hp: i32,
    pub rubble_toughness: i32,
}

/// What a new battle starts with.
pub const RULES: Rules = Rules {
    version: 3,
    actions_per_turn: 2,
    close_range: 5,
    height_bonus: 20,
    bonus_height: STOREY,
    reaction_percent: 70,
    lowest_chance: 5,
    highest_chance: 95,
    flank_critical_bonus: 50,
    critical_damage: 2,
    low_cover: LOW_COVER,
    high_cover: HIGH_COVER,
    cliff_height: HIGH,
    step_cost: 2,
    diagonal_cost: 3,
    vault_cost: 3,
    easy_step: 2,
    highest_step: LOW,
    eye_height: 6,
    lean_height: HIGH,
    glass_height: HIGH,
    throw_height: 3 * STOREY,
    blast_height: STOREY,
    fall_damage: 2,
    fall_height: STOREY,
    collapse_damage: 3,
    rubble_height: LOW,
    rubble_hp: 6,
    rubble_toughness: EXPLOSIONS,
};

/// Say what is wrong with a set of rules that makes no sense or has huge numbers.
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
