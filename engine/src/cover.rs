//! Cover: what the things around a tile take off the chance to hit somebody on it.

use std::cmp::Reverse;

use crate::battle::terrain_grid::{Spot, TerrainGrid};
use crate::map_data::{DIRECTIONS, Edge, ObstacleData, Position};
use crate::rules::Rules;

/// What protects somebody on one side.
#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub struct Cover {
    /// What it takes off the chance to hit, and 0 when there is none.
    pub amount: i32,
    /// The ID of the obstacle that gives it. The ground has no ID, so there is none when somebody
    /// stands below a step or a cliff.
    pub owner: Option<u32>,
}

/// Return the cover to the north, east, south and west of a tile.
#[must_use]
#[expect(
    clippy::module_name_repetitions,
    reason = "The Python engine calls it that too"
)]
pub fn cover_around(grid: &TerrainGrid, tile: Position) -> [i32; 4] {
    DIRECTIONS.map(|way| {
        grid.spot(tile)
            .map_or(0, |spot| cover_beside(grid, spot, way).amount)
    })
}

/// Return the best cover between a tile and an attacker.
///
/// Only the sides that face the attacker count. When two of them are equally good, it is the first
/// one in the order north, east, south, west.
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
        .filter(|(dx, dy)| dx * away_x + dy * away_y > 0)
        .map(|way| cover_beside(grid, spot, way))
        .fold(Cover::default(), |best, found| {
            if found.amount > best.amount {
                found
            } else {
                best
            }
        })
}

/// Return the cover on one side of a tile.
///
/// The best cover stops a shot. When two protect equally well, that is the ground, which nothing
/// can damage. Then it is whatever stands on the next tile, because a shot gets there before it
/// gets to a wall on the edge. After that, the lowest ID counts.
fn cover_beside(grid: &TerrainGrid, spot: &Spot, (dx, dy): (i32, i32)) -> Cover {
    let at = spot.position();
    let step = grid.spot(at.beside(dx, dy)).map_or(0, |beside| {
        beside.toward((-dx, -dy)) - spot.toward((dx, dy))
    });
    let rules = grid.rules();
    // Surfaces that meet within an easy step count as level.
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

/// Return the cover for somebody next to something that is higher by `step`.
const fn cover_below(rules: &Rules, step: i32) -> i32 {
    if step >= rules.cliff_height {
        rules.high_cover
    } else if step > rules.easy_step {
        rules.low_cover
    } else {
        0
    }
}

/// Return the cover that an obstacle gives somebody whose neighbor tile is higher by `step`.
///
/// Down in a ditch, an obstacle protects only with the part that sticks out.
fn cover_of(rules: &Rules, obstacle: &ObstacleData, step: i32) -> i32 {
    if step < 0 && !obstacle.tiles.is_empty() {
        obstacle
            .cover
            .min(cover_below(rules, obstacle.height + step))
    } else {
        obstacle.cover
    }
}
