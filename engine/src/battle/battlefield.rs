//! The map of a battle, with what each unit sees on it.

use std::collections::BTreeMap;

use super::terrain_grid::{PendingCollapse, TerrainGrid};
use crate::map_data::{ObstacleData, Position};
use crate::sight;

/// How many tiles fit into one word of a set.
const BITS: usize = 64;

/// A map that remembers what each unit sees, until that unit moves or the map changes.
///
/// Any change to the map throws every view away, because a wall can matter to somebody far from it.
/// Nothing can change the map without that, because the map can only be read from outside.
#[derive(Clone, Debug)]
pub(super) struct Battlefield {
    grid: TerrainGrid,
    /// Where each unit stood when it looked around, and what it saw, by the ID of the unit.
    views: BTreeMap<u32, (Position, Tiles)>,
}

/// Somebody who looks around.
pub(super) struct Watcher {
    pub unit: u32,
    pub from: Position,
    /// How far it sees.
    pub radius: u32,
}

/// Some tiles of a map, with one bit for each tile in its list of spots.
///
/// Putting the views of a squad together happens after every step, so it has to be fast. The list
/// is in the order of the positions, and nothing changes it without throwing the views away.
#[derive(Clone, Debug)]
struct Tiles {
    words: Vec<u64>,
}

impl Tiles {
    fn none(grid: &TerrainGrid) -> Self {
        let count = grid.spots().len().div_ceil(BITS);
        Self {
            words: vec![0; count],
        }
    }

    fn insert(&mut self, index: usize) {
        if let Some(word) = self.words.get_mut(index / BITS) {
            *word |= 1 << (index % BITS);
        }
    }

    fn add(&mut self, others: &Self) {
        for (word, other) in self.words.iter_mut().zip(&others.words) {
            *word |= other;
        }
    }

    /// List the positions in their order.
    fn positions(&self, grid: &TerrainGrid) -> Vec<Position> {
        let mut positions = Vec::new();
        for (spots, &word) in grid.spots().chunks(BITS).zip(&self.words) {
            let seen = spots.iter().enumerate();
            positions.extend(
                seen.filter(|&(bit, _)| (word >> bit) & 1 == 1)
                    .map(|(_, spot)| spot.position()),
            );
        }
        positions
    }
}

impl Battlefield {
    pub(super) const fn new(grid: TerrainGrid) -> Self {
        Self {
            grid,
            views: BTreeMap::new(),
        }
    }

    pub(super) const fn grid(&self) -> &TerrainGrid {
        &self.grid
    }

    /// Return every tile that at least one of these units sees, in the order of their positions.
    pub(super) fn seen_by(&mut self, watchers: impl Iterator<Item = Watcher>) -> Vec<Position> {
        let mut seen = Tiles::none(&self.grid);
        for watcher in watchers {
            let look = || (watcher.from, look_around(&self.grid, &watcher));
            let (from, tiles) = self.views.entry(watcher.unit).or_insert_with(look);
            if *from != watcher.from {
                (*from, *tiles) = look();
            }
            seen.add(tiles);
        }
        seen.positions(&self.grid)
    }

    /// Return what is remembered of a view, without looking around.
    pub(super) fn remembered_view(&self, unit: u32) -> Option<(Position, Vec<Position>)> {
        let (from, tiles) = self.views.get(&unit)?;
        Some((*from, tiles.positions(&self.grid)))
    }

    /// See `TerrainGrid::damage`.
    pub(super) fn damage(&mut self, obstacle: u32, amount: i32) -> Option<i32> {
        let left = self.grid.damage(obstacle, amount);
        if left == Some(0) {
            self.views.clear();
        }
        left
    }

    /// See `TerrainGrid::use_door`.
    pub(super) fn use_door(&mut self, door: u32) -> Option<bool> {
        self.views.clear();
        self.grid.use_door(door)
    }

    /// See `TerrainGrid::weaken`.
    pub(super) fn weaken(&mut self, pending: PendingCollapse) -> Vec<usize> {
        self.grid.weaken(pending)
    }

    /// See `TerrainGrid::collapse`.
    pub(super) fn collapse(&mut self, building: usize) -> Option<Vec<ObstacleData>> {
        self.views.clear();
        self.grid.collapse(building)
    }
}

fn look_around(grid: &TerrainGrid, watcher: &Watcher) -> Tiles {
    let mut tiles = Tiles::none(grid);
    let visible = sight::visible_from(grid, watcher.from, watcher.radius);
    for index in visible.into_iter().filter_map(|tile| grid.index_of(tile)) {
        tiles.insert(index);
    }
    tiles
}
