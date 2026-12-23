//! Grenades: where they can fly, what they break and whom they hurt.

use std::collections::BTreeSet;

use crate::battle::terrain_grid::{Spot, TerrainGrid};
use crate::events::Grenade;
use crate::map_data::{DIRECTIONS, EXPLOSIONS, Edge, Position};
use crate::sight::{self, Flight};

/// Say whether a grenade can fly from one tile to another.
///
/// It goes along any line of sight, or in an arc over what is in the way.
#[must_use]
pub fn can_throw(grid: &TerrainGrid, start: Position, at: Position) -> bool {
    sight::can_see(grid, start, at) || sight::is_open(grid, start, at, Flight::Arc)
}

/// List the glass walls that a grenade breaks on its way, in the order it gets there.
///
/// It takes the first way without any glass, or the first one of all. The lines of sight come
/// first, in their own order, and then the arc.
#[must_use]
pub fn glass_in_the_way(grid: &TerrainGrid, start: Position, at: Position) -> Vec<u32> {
    let arc = sight::is_open(grid, start, at, Flight::Arc).then_some((start, at, Flight::Arc));
    sight::sight_lines(grid, start, at)
        .into_iter()
        .map(|(from, to)| (from, to, Flight::Line))
        .chain(arc)
        .map(|(from, to, flight)| sight::shattered_by(grid, from, to, flight))
        .min_by_key(|panes| !panes.is_empty())
        .unwrap_or_default()
}

/// List the tiles where an explosion hurts people, in the order of their positions. Only tiles
/// that people can stand on count.
///
/// - `limit` is the highest squared distance from the middle.
///
/// Whatever would block a line of sight from the middle protects them, and nobody can lean away
/// from it. The height of a tile decides whether it is in reach, and not its level.
#[must_use]
pub fn blast_tiles(grid: &TerrainGrid, center: Position, limit: u32) -> Vec<Position> {
    in_reach(grid, center, limit)
        .filter(|spot| spot.is_passable())
        .map(Spot::position)
        .filter(|&tile| sight::is_open(grid, center, tile, Flight::Line))
        .collect()
}

/// List the IDs of the obstacles that an explosion damages, from the lowest to the highest.
///
/// They touch a tile in reach. One on another level counts only if somebody in the middle could see
/// that tile. A wall in front of an obstacle does not protect it.
#[must_use]
pub fn obstacles_in_blast(grid: &TerrainGrid, center: Position, grenade: &Grenade) -> Vec<u32> {
    let touched: BTreeSet<u32> = in_reach(grid, center, grenade.wall_blast)
        .map(Spot::position)
        .filter(|&tile| tile.level == center.level || sight::can_see(grid, center, tile))
        .flat_map(|tile| DIRECTIONS.map(|(dx, dy)| Edge::beside(tile, dx, dy)))
        .flat_map(|edge| grid.all_on(edge))
        .filter(|obstacle| obstacle.data().toughness <= EXPLOSIONS)
        .map(|obstacle| obstacle.data().id)
        .collect();
    touched.into_iter().collect()
}

/// List the tiles where a grenade would hurt people after it has broken what it can, in the order
/// of their positions.
#[must_use]
pub fn danger_zone(grid: &TerrainGrid, center: Position, grenade: &Grenade) -> Vec<Position> {
    let would_break = |id: &u32| {
        let obstacle = grid.obstacle(*id);
        obstacle.is_some_and(|obstacle| obstacle.hp() <= grenade.wall_damage)
    };
    let mut broken = obstacles_in_blast(grid, center, grenade);
    broken.retain(would_break);
    if broken.is_empty() {
        blast_tiles(grid, center, grenade.blast)
    } else {
        blast_tiles(&grid.without(&broken), center, grenade.blast)
    }
}

/// List the tiles close enough to an explosion and at about its height, on any level.
fn in_reach(grid: &TerrainGrid, center: Position, limit: u32) -> impl Iterator<Item = &Spot> {
    let reach_up = grid.rules().blast_height;
    let height = grid.spot(center).map(Spot::middle);
    grid.spots_near(center, limit.into())
        .filter(move |spot| height.is_some_and(|height| (spot.middle() - height).abs() < reach_up))
}
