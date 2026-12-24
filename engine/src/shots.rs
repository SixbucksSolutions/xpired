//! Shots: who can fire at whom, and with what chance.
//!
//! The chance that a player is offered, the one a bot expects and the one a shot has all come from
//! [`shot_odds`].
//!
//! The rules are in `docs/rules.md#shots`.

use crate::battle::terrain_grid::TerrainGrid;
use crate::cover::{Cover, cover_against};
use crate::events::Weapon;
use crate::map_data::Position;
use crate::rules::Rules;
use crate::sight;

/// What the odds of a shot need to know about whoever fires it.
#[derive(Clone, Copy, Debug)]
pub struct Shooter<'unit> {
    /// The chance to hit in percent, before anything else changes it.
    pub aim: i32,
    /// How many tiles away it can see.
    pub sight: u32,
    pub weapon: &'unit Weapon,
}

/// The line a shot takes, and what that means for it.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ShotOdds {
    /// The two ends of the line. One of them is beside its unit when that unit leans out.
    pub start: Position,
    pub end: Position,
    /// The chance to hit in percent, with everything counted in.
    pub chance: i32,
    /// The target's best cover against this line.
    pub cover: Cover,
    /// Whether that is less than low cover.
    pub is_flanked: bool,
}

/// Say whether a unit on the tile `start` has a line of fire to somebody on the tile `target`, near
/// enough for its own sight or for the reach of its weapon.
///
/// This does not ask whether its team sees the target, or whether the unit has a shot and actions
/// left.
#[must_use]
pub fn has_shot(
    grid: &TerrainGrid,
    shooter: Shooter<'_>,
    start: Position,
    target: Position,
) -> bool {
    let farthest = u64::from(shooter.sight.max(shooter.weapon.reach));
    start.distance_squared(target) <= farthest.pow(2) && sight::can_see(grid, start, target)
}

/// Work out the odds of a shot from the tile `start` at somebody on the tile `target`.
///
/// This does not ask whether the shooter can fire there. If no line is open, it goes by the
/// straight line between the two tiles. `is_reaction` says whether it is a shot on overwatch.
///
/// Of all open lines, the shooter takes the first one that leaves the target the least cover. Cover
/// counts from where that line starts, which can be a tile the shooter leans into. Distance and
/// height count from the tile where the shooter stands.
///
/// # Panics
///
/// Panics when there is no tile at `start` or `target`.
#[must_use]
#[expect(
    clippy::expect_used,
    clippy::panic,
    reason = "Every unit is on a tile of the map, and no two tiles are farther apart than that"
)]
pub fn shot_odds(
    grid: &TerrainGrid,
    shooter: Shooter<'_>,
    start: Position,
    target: Position,
    is_reaction: bool,
) -> ShotOdds {
    let (Some(here), Some(there)) = (grid.spot(start), grid.spot(target)) else {
        panic!("A shot from {start:?} to {target:?} needs a tile at both ends.")
    };
    let ((from, to), cover) = sight::sight_lines(grid, start, target)
        .into_iter()
        .map(|line| (line, cover_against(grid, target, line.0)))
        .min_by_key(|(_, cover)| cover.amount)
        .unwrap_or_else(|| ((start, target), cover_against(grid, target, start)));
    let (weapon, rules) = (shooter.weapon, grid.rules());
    // `isqrt` is the square root, rounded down to a whole number.
    let distance = i32::try_from(start.distance_squared(target).isqrt())
        .expect("Two tiles are farther apart than a map is long.");
    let beyond = distance - rules.close_range;

    let mut chance = shooter.aim + weapon.aim - cover.amount;
    chance += if beyond < 0 {
        weapon.near * -beyond
    } else {
        -(weapon.far * beyond)
    };
    if here.middle() - there.middle() >= rules.bonus_height {
        chance += rules.height_bonus;
    }
    if is_reaction {
        // The chance can be below 0 here. `div_euclid` still rounds down then, as `//` does in the
        // sim engine in Python. `/` would round toward 0.
        chance = (chance * rules.reaction_percent).div_euclid(100);
    }
    ShotOdds {
        start: from,
        end: to,
        chance: chance.clamp(rules.lowest_chance, rules.highest_chance),
        cover,
        // Poor cover, such as a wire fence, does not keep anybody from being flanked.
        is_flanked: cover.amount < rules.low_cover,
    }
}

/// Return the chance that a hit is critical, in percent.
///
/// It can be below 0 or above 100, which means never or always. Shots on overwatch are never
/// critical, and this does not look at that.
#[must_use]
pub const fn critical_chance(rules: &Rules, weapon: &Weapon, odds: &ShotOdds) -> i32 {
    weapon.critical
        + if odds.is_flanked {
            rules.flank_critical_bonus
        } else {
            0
        }
}
