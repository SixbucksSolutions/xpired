//! The map of a battle, with what each unit sees on it.

use std::collections::BTreeMap;

use crate::grid::Grid;
use crate::map_data::{ObstacleData, Position};
use crate::sight;

/// A map that remembers what each unit sees, until that unit moves or the map changes.
///
/// Any change to the map throws every view away, because a wall can matter to somebody far from it.
/// Nothing can change the map without that, because the map can only be read from outside.
#[derive(Clone, Debug)]
pub(super) struct Field {
    grid: Grid,
    /// Where each unit stood when it looked around, and what it saw, by the ID of the unit.
    views: BTreeMap<u32, (Position, Vec<Position>)>,
}

impl Field {
    pub(super) const fn new(grid: Grid) -> Self {
        Self {
            grid,
            views: BTreeMap::new(),
        }
    }

    pub(super) const fn grid(&self) -> &Grid {
        &self.grid
    }

    /// Return every tile that a unit sees, in the order of their positions.
    pub(super) fn view(&mut self, unit: u32, from: Position, radius: u32) -> &[Position] {
        let look = |grid| (from, sight::visible_from(grid, from, radius));
        let (seen_from, tiles) = self.views.entry(unit).or_insert_with(|| look(&self.grid));
        if *seen_from != from {
            (*seen_from, *tiles) = look(&self.grid);
        }
        tiles
    }

    /// Return what is remembered of a view, without looking around.
    pub(super) fn remembered_view(&self, unit: u32) -> Option<(Position, &[Position])> {
        let (from, tiles) = self.views.get(&unit)?;
        Some((*from, tiles))
    }

    /// See `Grid::damage`.
    pub(super) fn damage(&mut self, obstacle: u32, amount: i32) -> Option<i32> {
        let left = self.grid.damage(obstacle, amount);
        if left == Some(0) {
            self.views.clear();
        }
        left
    }

    /// See `Grid::use_door`.
    pub(super) fn use_door(&mut self, door: u32) -> Option<bool> {
        self.views.clear();
        self.grid.use_door(door)
    }

    /// See `Grid::collapse`.
    pub(super) fn collapse(&mut self, building: usize) -> Option<Vec<ObstacleData>> {
        self.views.clear();
        self.grid.collapse(building)
    }
}
