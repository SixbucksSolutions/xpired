//! Cover: what the things around a tile take off the chance to hit somebody on it.
//!
//! The rules are in `docs/rules.md#cover`.

use std::cmp::Reverse;

use crate::battle::terrain_grid::{Spot, TerrainGrid};
use crate::map_data::{DIRECTIONS, Edge, ObstacleData, Position};
use crate::rules::Rules;

/// What protects somebody on one side.
#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub struct Cover {
    /// What it takes off the chance to hit, in percent, and 0 when there is none.
    pub amount: i32,
    /// The ID of the obstacle that gives it. This is empty when it is the ground, because somebody
    /// stands below a step or a cliff, and when there is no cover.
    pub owner: Option<u32>,
}

/// Return what the cover on each side of a tile takes off the chance to hit somebody there: north,
/// east, south and west, in this order. It is 0 where there is none.
#[must_use]
#[expect(
    clippy::module_name_repetitions,
    reason = "The sim engine in Python calls it that too"
)]
pub fn cover_around(grid: &TerrainGrid, tile: Position) -> [i32; 4] {
    DIRECTIONS.map(|way| {
        grid.spot(tile)
            .map_or(0, |spot| cover_beside(grid, spot, way).amount)
    })
}

/// Return the best cover that somebody on a tile has against an attacker on another one.
///
/// Only the sides that face the attacker count: the north side does if the attacker is farther
/// north, and so on. When two of them are equally good, it is the first one in the order north,
/// east, south, west.
#[must_use]
#[expect(
    clippy::module_name_repetitions,
    reason = "It reads better where it is used"
)]
pub fn cover_against(grid: &TerrainGrid, tile: Position, attacker: Position) -> Cover {
    let Some(spot) = grid.spot(tile) else {
        return Cover::default();
    };
    let (away_x, away_y) = (attacker.x - tile.x, attacker.y - tile.y);
    DIRECTIONS
        .into_iter()
        // This is a dot product. It is above 0 when the attacker is somewhere on this side of the
        // tile. If the attacker is 5 to the east and 2 to the north, (5, -2), it gives 2 for the
        // north side, 5 for the east, -2 for the south and -5 for the west. So the north and the
        // east side count.
        .filter(|(dx, dy)| dx * away_x + dy * away_y > 0)
        .map(|way| cover_beside(grid, spot, way))
        // `max_by_key` would return the last of several equally good ones, and the rules want the
        // first.
        .fold(Cover::default(), |best, found| {
            if found.amount > best.amount {
                found
            } else {
                best
            }
        })
}

/// Return the best cover on one side of a tile, from the ground or from an obstacle.
///
/// When two protect equally well, it is the ground, which nothing can damage. Then it is what
/// stands on the next tile, because a shot gets there before it gets to a wall on the edge. After
/// that, the lowest ID counts.
fn cover_beside(grid: &TerrainGrid, spot: &Spot, (dx, dy): (i32, i32)) -> Cover {
    let at = spot.position();
    // This is how much higher the next tile is where the two meet, and below 0 when it is lower.
    let step = grid.spot(at.beside(dx, dy)).map_or(0, |beside| {
        beside.toward((-dx, -dy)) - spot.toward((dx, dy))
    });
    let rules = grid.rules();
    let step = if step.abs() > rules.easy_step {
        step
    } else {
        0
    };
    let ground = Cover {
        amount: cover_below(rules, step),
        owner: None,
    };
    grid.standing_on(Edge::beside(at, dx, dy))
        .map(|obstacle| (cover_of(rules, obstacle, step), obstacle))
        .min_by_key(|(amount, obstacle)| (Reverse(*amount), obstacle.tiles.is_empty(), obstacle.id))
        .filter(|(amount, _)| *amount > ground.amount)
        .map_or(ground, |(amount, obstacle)| Cover {
            amount,
            owner: Some(obstacle.id),
        })
}

/// Return the cover from something beside somebody that is higher than their own ground by `step`.
const fn cover_below(rules: &Rules, step: i32) -> i32 {
    if step >= rules.cliff_height {
        rules.high_cover
    } else if step > rules.easy_step {
        rules.low_cover
    } else {
        0
    }
}

/// Return the cover that an obstacle gives somebody whose next tile is higher by `step`, or lower
/// if that is negative.
///
/// On a lower tile, only the part that sticks out protects. With the usual rules, a crate of height
/// 8 in a ditch that is 4 deep sticks out by 4, which is as good as a step of 4 in the ground: low
/// cover. An obstacle on an edge stands on the higher side, so it always sticks out completely.
fn cover_of(rules: &Rules, obstacle: &ObstacleData, step: i32) -> i32 {
    if step < 0 && !obstacle.tiles.is_empty() {
        obstacle
            .cover
            .min(cover_below(rules, obstacle.height + step))
    } else {
        obstacle.cover
    }
}
