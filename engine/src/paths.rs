//! Movement: where a unit can go from a tile, and what it costs.
//!
//! The map does not know the units, so nobody is in the way here unless the caller says so.

use std::cmp::Reverse;
use std::collections::BinaryHeap;

use crate::battle::terrain_grid::{Spot, TerrainGrid};
use crate::map_data::{DIAGONALS, DIRECTIONS, Edge, Position};

/// A tile somebody can get to.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct Stop {
    pub tile: Position,
    /// What the whole path to it costs.
    pub cost: u32,
    /// The tile before this one on a cheapest path, and nothing where the path starts.
    pub previous: Option<Position>,
}

/// List the tiles one step away, each with its movement cost.
///
/// They come in this order: north, east, south, west, northeast, southeast, southwest, northwest
/// and then ladders and stairs in the order of the map's list. A ladder can lead to a tile that
/// is also a plain step away, and then that tile is listed twice.
#[must_use]
pub fn neighbors(grid: &TerrainGrid, tile: Position) -> Vec<(Position, u32)> {
    grid.index_of(tile).map_or_else(Vec::new, |start| {
        steps_from(grid, start)
            .map(|(target, cost)| (grid.numbered(target).position(), cost))
            .collect()
    })
}

/// List every tile somebody can get to, in the order of their positions.
///
/// The start is one of them, with a cost of 0. The list is empty only when there is no tile at the
/// start.
///
/// - `budget` is the most that a path may cost. Without it, there is no limit.
/// - `avoid` lists tiles that no path may enter.
///
/// When several paths to a tile cost the same, the previous tile is the one that is cheapest to
/// get to, and the first by position if there are still several.
#[must_use]
#[expect(
    clippy::indexing_slicing,
    reason = "Both lists have a place for every number that a tile can have"
)]
pub fn reach(
    grid: &TerrainGrid,
    start: Position,
    budget: Option<u32>,
    avoid: &[Position],
) -> Vec<Stop> {
    let Some(start) = grid.index_of(start) else {
        return Vec::new();
    };
    let count = grid.spots().len();
    let mut barred = vec![false; count];
    for tile in avoid.iter().filter_map(|&tile| grid.index_of(tile)) {
        barred[tile] = true;
    }
    let mut found = vec![None; count];
    found[start] = Some((0, None));
    // Spots are in the order of their positions, so the lower of two numbers comes first by
    // position too.
    let mut queue = BinaryHeap::from([Reverse((0, start))]);
    while let Some(Reverse((cost, tile))) = queue.pop() {
        if found[tile].is_some_and(|(best, _)| best < cost) {
            continue;
        }
        for (target, step) in steps_from(grid, tile) {
            let total = cost + step;
            if barred[target] || budget.is_some_and(|most| total > most) {
                continue;
            }
            if found[target].is_none_or(|(best, _)| total < best) {
                found[target] = Some((total, Some(tile)));
                queue.push(Reverse((total, target)));
            }
        }
    }
    let position = |number: usize| grid.numbered(number).position();
    found
        .into_iter()
        .enumerate()
        .filter_map(|(tile, stop)| {
            stop.map(|(cost, previous)| Stop {
                tile: position(tile),
                cost,
                previous: previous.map(position),
            })
        })
        .collect()
}

/// List the numbers of the spots one step away from a spot, each with its cost.
fn steps_from(grid: &TerrainGrid, start: usize) -> impl Iterator<Item = (usize, u32)> {
    let here = grid.numbered(start);
    let at = here.position();
    let straight = DIRECTIONS.into_iter().filter_map(move |(dx, dy)| {
        let target = standable(grid, at.beside(dx, dy))?;
        Some((target, cost_over(grid, Edge::beside(at, dx, dy))?))
    });
    let diagonal = DIAGONALS.into_iter().filter_map(move |(dx, dy)| {
        let target = standable(grid, at.beside(dx, dy))?;
        is_open_corner(grid, at, dx, dy).then_some((target, grid.rules().diagonal_cost))
    });
    let linked = here
        .links()
        .iter()
        .copied()
        .filter(|&(target, _)| grid.numbered(target).is_standable());
    straight
        .chain(diagonal)
        .chain(linked)
        .map(|(target, cost)| (target, cost + extra(here, grid.numbered(target))))
}

/// Return what the ground adds to a step: the higher cost of the two tiles.
fn extra(a: &Spot, b: &Spot) -> u32 {
    a.cost().max(b.cost())
}

fn standable(grid: &TerrainGrid, tile: Position) -> Option<usize> {
    grid.index_of(tile)
        .filter(|&index| grid.numbered(index).is_standable())
}

/// Return the cost of a step across an edge between two tiles, or None if nobody gets across.
///
/// A low wall and a step in the ground on the same edge are too high together.
fn cost_over(grid: &TerrainGrid, edge: Edge) -> Option<u32> {
    let (rules, side) = (grid.rules(), grid.side(edge)?);
    let is_easy = side.step <= rules.easy_step;
    match side.barrier {
        None if is_easy => Some(rules.step_cost),
        None => (side.step <= rules.highest_step).then_some(rules.vault_cost),
        Some(barrier) => (barrier.crossable && is_easy).then_some(rules.vault_cost),
    }
}

fn is_open_corner(grid: &TerrainGrid, tile: Position, dx: i32, dy: i32) -> bool {
    let (beside, ahead) = (tile.beside(dx, 0), tile.beside(0, dy));
    standable(grid, beside).is_some()
        && standable(grid, ahead).is_some()
        && is_open(grid, Edge::beside(tile, dx, 0))
        && is_open(grid, Edge::beside(tile, 0, dy))
        && is_open(grid, Edge::beside(beside, 0, dy))
        && is_open(grid, Edge::beside(ahead, dx, 0))
}

fn is_open(grid: &TerrainGrid, edge: Edge) -> bool {
    grid.side(edge)
        .is_some_and(|side| side.barrier.is_none() && side.step <= grid.rules().easy_step)
}
