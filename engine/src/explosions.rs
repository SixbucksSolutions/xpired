//! Grenades: where they can fly, what they break and whom they hurt.
//!
//! The rules are in `docs/rules.md#grenades`.

use std::collections::BTreeSet;

use crate::battle::terrain_grid::{Spot, TerrainGrid};
use crate::events::Grenade;
use crate::map_data::{DIRECTIONS, EXPLOSIONS, Edge, Position};
use crate::sight::{self, Flight};

/// Say whether a grenade can fly from one tile to another.
///
/// It goes along any line of sight, or in an arc over what is in the way. This does not ask how far
/// the thrower can throw, or whether their team sees the tile.
#[must_use]
pub fn can_throw(grid: &TerrainGrid, start: Position, at: Position) -> bool {
    sight::can_see(grid, start, at) || sight::is_open(grid, start, at, Flight::Arc)
}

/// List the IDs of the glass walls that a grenade breaks on its way, in the order it gets there.
///
/// It takes the first way without a glass wall, or the first one of all when there is one on each.
/// The lines of sight come first, in the order of [`sight::sight_lines`], and then the arc. When
/// there is no way at all, the list is empty.
#[must_use]
pub fn glass_in_the_way(grid: &TerrainGrid, start: Position, at: Position) -> Vec<u32> {
    let arc = sight::is_open(grid, start, at, Flight::Arc).then_some((start, at, Flight::Arc));
    sight::sight_lines(grid, start, at)
        .into_iter()
        .map(|(from, to)| (from, to, Flight::Line))
        .chain(arc)
        .map(|(from, to, flight)| sight::shattered_by(grid, from, to, flight))
        // `false` comes before `true`, so this takes the first way without glass. If all have some,
        // it is the first one, because `min_by_key` returns the first of several equal ones.
        .min_by_key(|panes| !panes.is_empty())
        .unwrap_or_default()
}

/// List the tiles where an explosion hurts people, in the order of their positions. Tiles with
/// ground that nobody can walk on are left out, and those with an obstacle on them are not.
///
/// - `limit` is the highest squared distance from `center`, where it explodes.
///
/// Whatever blocks a line of sight from `center` protects people, and nobody leans for this. The
/// height of a tile decides whether it is in reach, and not its level.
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
/// They stand on a tile within the grenade's `wall_blast`, on one of its edges or on a tile right
/// beside it. A tile on another level counts only if somebody at `center` could see it, even by
/// leaning. A wall in front of an obstacle on the same level does not protect it. What an explosion
/// cannot damage is left out.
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

/// List the tiles where a grenade would hurt people after the explosion has broken what it can, in
/// the order of their positions. This changes nothing.
///
/// It leaves out that glass walls break on the way there, which is a mistake. See
/// `docs/rules.md#where-both-sim-engines-are-wrong`.
#[must_use]
pub fn danger_zone(grid: &TerrainGrid, center: Position, grenade: &Grenade) -> Vec<Position> {
    let broken = destroyed_by(grid, center, grenade);
    if broken.is_empty() {
        blast_tiles(grid, center, grenade.blast)
    } else {
        blast_tiles(&grid.without(&broken), center, grenade.blast)
    }
}

/// List the IDs of everything that a throw from `start` destroys: the glass walls on the way, in the
/// order the grenade gets there, and then what the explosion destroys once they are gone. This changes
/// nothing.
#[must_use]
pub fn broken_by(grid: &TerrainGrid, start: Position, at: Position, grenade: &Grenade) -> Vec<u32> {
    let mut broken = glass_in_the_way(grid, start, at);
    // Glass can be in the way of the explosion too, because nobody leans across an edge with a pane on
    // it. So what is destroyed is worked out on a map without it. Such a copy takes long to make.
    let destroyed = if broken.is_empty() {
        destroyed_by(grid, at, grenade)
    } else {
        destroyed_by(&grid.without(&broken), at, grenade)
    };
    broken.extend(destroyed);
    broken
}

fn destroyed_by(grid: &TerrainGrid, center: Position, grenade: &Grenade) -> Vec<u32> {
    let mut obstacles = obstacles_in_blast(grid, center, grenade);
    obstacles.retain(|&id| grid.standing(id).hp() <= grenade.wall_damage);
    obstacles
}

fn in_reach(grid: &TerrainGrid, center: Position, limit: u32) -> impl Iterator<Item = &Spot> {
    let reach_up = grid.rules().blast_height;
    let height = grid.spot(center).map(Spot::middle);
    grid.spots_near(center, limit.into())
        .filter(move |spot| height.is_some_and(|height| (spot.middle() - height).abs() < reach_up))
}
