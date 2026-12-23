//! Shots: who can fire at whom, and with what chance.
//!
//! The chance that a player is offered, the one a bot expects and the one a shot has all come from
//! [`shot_odds`].

use crate::battle::terrain_grid::{Spot, TerrainGrid};
use crate::cover::{Cover, cover_against};
use crate::events::Weapon;
use crate::map_data::Position;
use crate::rules::Rules;
use crate::sight;

/// This is farther than any two tiles on a map can be apart.
const FARTHEST: i32 = 10_000;

/// What a shot needs to know about whoever fires it.
#[derive(Clone, Copy, Debug)]
pub struct Shooter<'unit> {
    pub aim: i32,
    pub sight: u32,
    pub weapon: &'unit Weapon,
}

/// The line a shot takes, and what that means for it.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ShotOdds {
    /// The two ends of the line. One of them is beside its unit when that unit leans out.
    pub start: Position,
    pub end: Position,
    pub chance: i32,
    pub cover: Cover,
    pub is_flanked: bool,
}

/// Say whether a unit on one tile could hit another, if its side sees the target.
///
/// It can when it sees the target itself, or when a teammate does and the weapon reaches that far.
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

/// Work out the chance to hit between two tiles, ignoring whether the shooter can see.
///
/// Of all open lines, the shooter takes the first one that leaves the target the least cover. Cover
/// counts from where that line starts, which can be a tile the shooter leans into. Distance and
/// height count from the tile where the shooter stands.
#[must_use]
pub fn shot_odds(
    grid: &TerrainGrid,
    shooter: Shooter<'_>,
    start: Position,
    target: Position,
    is_reaction: bool,
) -> ShotOdds {
    let ((from, to), cover) = sight::sight_lines(grid, start, target)
        .into_iter()
        .map(|line| (line, cover_against(grid, target, line.0)))
        .min_by_key(|(_, cover)| cover.amount)
        .unwrap_or_else(|| ((start, target), cover_against(grid, target, start)));
    let (weapon, rules) = (shooter.weapon, grid.rules());
    let distance = i32::try_from(start.distance_squared(target).isqrt()).unwrap_or(FARTHEST);
    let beyond = distance.min(FARTHEST) - rules.close_range;
    let height = |tile| grid.spot(tile).map_or(0, Spot::middle);

    let mut chance = shooter.aim + weapon.aim - cover.amount;
    chance += if beyond < 0 {
        weapon.near * -beyond
    } else {
        -(weapon.far * beyond)
    };
    if height(start) - height(target) >= rules.bonus_height {
        chance += rules.height_bonus;
    }
    if is_reaction {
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

/// Return the chance that a hit is critical. Shots on overwatch never are.
#[must_use]
pub const fn critical_chance(rules: &Rules, weapon: &Weapon, odds: &ShotOdds) -> i32 {
    weapon.critical
        + if odds.is_flanked {
            rules.flank_critical_bonus
        } else {
            0
        }
}
