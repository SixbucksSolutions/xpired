//! The current state of a map: its tiles, and the obstacles on and between them.
//!
//! Obstacles matter to everybody else through the edges they are on. A crate is on the four
//! edges around its tile, so walls and crates share one set of rules.
#![expect(
    clippy::indexing_slicing,
    reason = "The indexes are made here, and `check` has seen every number from outside"
)]

use std::collections::{BTreeMap, BTreeSet};
use std::error::Error;
use std::fmt;
use std::mem;
use std::ops::Range;

use crate::map_data::{
    DIRECTIONS, Edge, Link, MapData, NORTH_EDGE, ObstacleData, Position, Structure, Tile, WEST_EDGE,
};
use crate::rules::Rules;

// These limits are far beyond any map we want. They keep every sum in the engine inside its type.
const MOST_TILES: usize = 1_000_000;
const LONGEST_SIDE: i32 = 2_000;
const HIGHEST_LEVEL: i32 = 1_000;
const GREATEST_HEIGHT: i32 = 10_000;
const HIGHEST_COST: u32 = 1_000;

/// What is wrong with a map or its rules.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct BadMapError(String);

impl fmt::Display for BadMapError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(&self.0)
    }
}

impl Error for BadMapError {}

/// Return an error with this message unless something is true.
fn check(is_fine: bool, message: impl FnOnce() -> String) -> Result<(), BadMapError> {
    if is_fine {
        Ok(())
    } else {
        Err(BadMapError(message()))
    }
}

/// A tile, with what the rest of the map says about it at the moment.
#[derive(Clone, Debug)]
pub struct Spot {
    tile: Tile,
    /// Whether its terrain is something people can stand on.
    is_passable: bool,
    /// What its terrain adds to the cost of a step.
    cost: u32,
    /// Whether an obstacle stands on it.
    is_taken: bool,
    /// Where ladders and stairs lead from here, by number in the list of spots, and their costs.
    links: Vec<(usize, u32)>,
}

impl Spot {
    #[must_use]
    pub const fn position(&self) -> Position {
        self.tile.at
    }

    #[must_use]
    pub const fn cost(&self) -> u32 {
        self.cost
    }

    #[must_use]
    pub fn links(&self) -> &[(usize, u32)] {
        &self.links
    }

    #[must_use]
    pub const fn is_standable(&self) -> bool {
        self.is_passable && !self.is_taken
    }

    /// Return how high somebody on this tile stands.
    #[must_use]
    pub const fn middle(&self) -> i32 {
        self.tile.height + self.tile.rise / 2
    }

    /// Return how high the surface is at a side or a corner, named by the way to it.
    #[must_use]
    pub const fn toward(&self, (dx, dy): (i32, i32)) -> i32 {
        let (up_x, up_y) = DIRECTIONS[self.tile.up];
        self.middle() + self.tile.rise / 2 * (dx * up_x + dy * up_y)
    }
}

/// What is on an edge of one level, where there is a tile beside it or a wall beside a hole.
#[derive(Clone, Copy, Debug)]
pub struct Side {
    pub level: i32,
    /// How high the ground or floor is there: the higher of its two sides. Beside a hole, this is
    /// how high the wall stands.
    pub surface: i32,
    /// How far apart the two surfaces are, and 0 when there is only one.
    pub step: i32,
    pub barrier: Option<Barrier>,
}

/// What all obstacles on one edge add up to. An open door is not part of it.
#[derive(Clone, Copy, Debug)]
pub struct Barrier {
    /// How far up it blocks sight, counted from the higher of the two surfaces.
    pub height: i32,
    pub crossable: bool,
}

/// An obstacle that is still there, with only what movement and sight need to know about it.
#[derive(Clone, Debug)]
struct Obstacle {
    height: i32,
    crossable: bool,
    /// Whether a door is open, and None for everything that is not a door.
    is_open: Option<bool>,
    tiles: Vec<Position>,
    /// The edges it is on. Those of an obstacle with tiles say which tile it stands on there, and
    /// the way from its middle to the edge.
    edges: Vec<(Edge, Option<Foot>)>,
}

type Foot = (Position, (i32, i32));

/// Things at places on the map, sorted by X, then Y, with those at one place next to each other.
///
/// Besides the things, this takes 8 bytes for every place in the rectangle around the map.
#[derive(Clone, Debug)]
struct Columns<T> {
    width: usize,
    height: usize,
    /// Where each place starts in the list, and one more for the end.
    starts: Vec<usize>,
    items: Vec<T>,
}

impl<T> Columns<T> {
    /// Sort things by their positions. Whatever is outside the map is left out.
    fn new(width: i32, height: i32, items: impl IntoIterator<Item = (Position, T)>) -> Self {
        let [width, height] = [width, height].map(|side| usize::try_from(side).unwrap_or(0));
        let mut columns = Self {
            width,
            height,
            starts: vec![0; width * height + 1],
            items: Vec::new(),
        };
        let mut sorted: Vec<(usize, i32, T)> = items
            .into_iter()
            .filter_map(|(at, item)| Some((columns.place(at.x, at.y)?, at.level, item)))
            .collect();
        sorted.sort_by_key(|&(place, level, _)| (place, level));
        for &(place, _, _) in &sorted {
            columns.starts[place + 1] += 1;
        }
        let mut total = 0;
        for start in &mut columns.starts {
            total += *start;
            *start = total;
        }
        columns.items = sorted.into_iter().map(|(_, _, item)| item).collect();
        columns
    }

    /// Return the number of a place, or None outside the map.
    fn place(&self, x: i32, y: i32) -> Option<usize> {
        let (x, y) = (usize::try_from(x).ok()?, usize::try_from(y).ok()?);
        (x < self.width && y < self.height).then_some(x * self.height + y)
    }

    /// Return where the things at a place are in the list. There are none outside the map.
    fn range(&self, x: i32, y: i32) -> Range<usize> {
        self.place(x, y)
            .map_or(0..0, |place| self.starts[place]..self.starts[place + 1])
    }
}

/// The current state of a map. Doors move, obstacles break and buildings can collapse.
#[derive(Clone, Debug)]
pub struct Grid {
    rules: Rules,
    width: i32,
    height: i32,
    spots: Columns<Spot>,
    /// The west and the north edges, by axis.
    sides: [Columns<Side>; 2],
    obstacles: BTreeMap<u32, Obstacle>,
    links: Vec<Link>,
    /// The buildings that still stand, by their number in the map's list.
    structures: BTreeMap<usize, Structure>,
}

impl Grid {
    /// Set up a map for a battle.
    ///
    /// # Errors
    ///
    /// Returns what is wrong when the map contradicts itself or is far larger than any we want.
    pub fn new(data: &MapData, rules: Rules) -> Result<Self, BadMapError> {
        check_rules(&rules)?;
        check_tiles(data)?;
        check_the_rest(data)?;
        let costs: BTreeMap<char, (bool, u32)> = data
            .terrain
            .iter()
            .map(|terrain| (terrain.letter, (terrain.passable, terrain.cost)))
            .collect();
        let spots = data.tiles.iter().map(|&tile| {
            let (is_passable, cost) = costs[&tile.terrain];
            Spot {
                tile,
                is_passable,
                cost,
                is_taken: false,
                links: Vec::new(),
            }
        });
        let mut grid = Self {
            rules,
            width: data.width,
            height: data.height,
            spots: Columns::new(0, 0, []),
            sides: [Columns::new(0, 0, []), Columns::new(0, 0, [])],
            obstacles: data
                .obstacles
                .iter()
                .map(|obstacle| (obstacle.id, Obstacle::new(obstacle)))
                .collect(),
            links: data.links.clone(),
            structures: data.structures.iter().cloned().enumerate().collect(),
        };
        grid.measure(spots);
        Ok(grid)
    }

    #[must_use]
    pub const fn rules(&self) -> &Rules {
        &self.rules
    }

    /// Return the width and the height in tiles.
    #[must_use]
    pub const fn size(&self) -> (i32, i32) {
        (self.width, self.height)
    }

    /// List all tiles in the order of their positions.
    #[must_use]
    pub fn spots(&self) -> &[Spot] {
        &self.spots.items
    }

    /// Return a tile by its number in the list of spots, as `index_of` and `Spot::links` give it.
    #[must_use]
    pub fn numbered(&self, index: usize) -> &Spot {
        &self.spots.items[index]
    }

    /// List the tiles at a place, from the lowest level up.
    #[must_use]
    pub fn column(&self, x: i32, y: i32) -> &[Spot] {
        &self.spots.items[self.spots.range(x, y)]
    }

    /// Return the number of a tile in the list of spots.
    #[must_use]
    pub fn index_of(&self, tile: Position) -> Option<usize> {
        self.spots
            .range(tile.x, tile.y)
            .find(|&index| self.spots.items[index].tile.at.level == tile.level)
    }

    #[must_use]
    pub fn spot(&self, tile: Position) -> Option<&Spot> {
        self.index_of(tile).map(|index| &self.spots.items[index])
    }

    /// List what is on an edge, on every level.
    #[must_use]
    pub fn sides(&self, edge: Edge) -> &[Side] {
        let sides = &self.sides[edge.axis];
        &sides.items[sides.range(edge.x, edge.y)]
    }

    /// Return what is on an edge, or None when there is neither a tile nor a wall.
    #[must_use]
    pub fn side(&self, edge: Edge) -> Option<Side> {
        self.sides(edge)
            .iter()
            .find(|side| side.level == edge.level)
            .copied()
    }

    /// Remove an obstacle, and say whether it was there.
    pub fn destroy(&mut self, obstacle: u32) -> bool {
        let was_there = self.obstacles.remove(&obstacle).is_some();
        if was_there {
            self.place_obstacles();
        }
        was_there
    }

    /// Open a closed door or close an open one, and say whether it is open now.
    ///
    /// Returns None when there is no such door.
    pub fn use_door(&mut self, door: u32) -> Option<bool> {
        let is_open = self.obstacles.get_mut(&door)?.is_open.as_mut()?;
        *is_open = !*is_open;
        let now = *is_open;
        self.place_obstacles();
        Some(now)
    }

    /// Bring down a building, by its number in the map's list, and say whether it still stood.
    ///
    /// Its floors and everything in it are gone, and what is left of its supports becomes rubble.
    pub fn collapse(&mut self, building: usize) -> bool {
        let Some(building) = self.structures.remove(&building) else {
            return false;
        };
        for id in &building.obstacles {
            if !building.supports.contains(id) {
                self.obstacles.remove(id);
            }
        }
        for id in &building.supports {
            if let Some(support) = self.obstacles.get_mut(id) {
                support.height = self.rules.rubble_height;
                support.crossable = true;
            }
        }
        let above: BTreeSet<Position> = building
            .tiles
            .into_iter()
            .filter(|tile| tile.level > 0)
            .collect();
        self.links
            .retain(|link| !above.contains(&link.a) && !above.contains(&link.b));
        let spots = mem::take(&mut self.spots.items);
        self.measure(
            spots
                .into_iter()
                .filter(|spot| !above.contains(&spot.tile.at)),
        );
        true
    }

    /// Work out everything that follows from the tiles, and place the obstacles on them.
    fn measure(&mut self, spots: impl IntoIterator<Item = Spot>) {
        let spots = spots.into_iter().map(|spot| (spot.tile.at, spot));
        self.spots = Columns::new(self.width, self.height, spots);
        self.sides = [WEST_EDGE, NORTH_EDGE].map(|axis| self.find_sides(axis));
        self.connect_links();
        self.place_obstacles();
    }

    fn find_sides(&self, axis: usize) -> Columns<Side> {
        let (dx, dy) = if axis == WEST_EDGE { (1, 0) } else { (0, 1) };
        let mut found = Vec::new();
        for spot in self.spots() {
            let at = spot.tile.at;
            let mut add = |edge: Position, surface: i32, other: Option<i32>| {
                let side = Side {
                    level: at.level,
                    surface: other.map_or(surface, |other| surface.max(other)),
                    step: other.map_or(0, |other| (surface - other).abs()),
                    barrier: None,
                };
                found.push((edge, side));
            };
            let before = self.spot(at.beside(-dx, -dy));
            let surface = spot.toward((-dx, -dy));
            add(at, surface, before.map(|before| before.toward((dx, dy))));
            // The tile after this one lists the edge between them, if there is such a tile.
            let after = at.beside(dx, dy);
            if self.spot(after).is_none() {
                add(after, spot.toward((dx, dy)), None);
            }
        }
        found.extend(self.find_walls_beside_holes(axis));
        Columns::new(self.width + 1, self.height + 1, found)
    }

    /// List the edges that have a wall and no tile on either side, such as those above stairs.
    ///
    /// A wall there stands at the height of the nearest tile of its level that does not slope. Of
    /// two that are equally near, the one whose position comes first counts.
    fn find_walls_beside_holes(&self, axis: usize) -> Vec<(Position, Side)> {
        let edges: BTreeSet<Position> = self
            .obstacles
            .values()
            .flat_map(|obstacle| &obstacle.edges)
            .filter(|(edge, foot)| edge.axis == axis && foot.is_none())
            .map(|&(edge, _)| Position {
                x: edge.x,
                y: edge.y,
                level: edge.level,
            })
            .collect();
        let (dx, dy) = if axis == WEST_EDGE { (1, 0) } else { (0, 1) };
        edges
            .into_iter()
            .filter(|&at| self.spot(at).is_none() && self.spot(at.beside(-dx, -dy)).is_none())
            .filter_map(|at| {
                let nearest = self
                    .spots()
                    .iter()
                    .map(|spot| &spot.tile)
                    .filter(|tile| tile.at.level == at.level && tile.rise == 0)
                    .min_by_key(|tile| (tile.at.x - at.x).pow(2) + (tile.at.y - at.y).pow(2))?;
                let side = Side {
                    level: at.level,
                    surface: nearest.height,
                    step: 0,
                    barrier: None,
                };
                Some((at, side))
            })
            .collect()
    }

    fn connect_links(&mut self) {
        for spot in &mut self.spots.items {
            spot.links.clear();
        }
        for link in &self.links {
            if let (Some(a), Some(b)) = (self.index_of(link.a), self.index_of(link.b)) {
                self.spots.items[a].links.push((b, link.cost));
                self.spots.items[b].links.push((a, link.cost));
            }
        }
    }

    /// Work out which edges and tiles are blocked.
    fn place_obstacles(&mut self) {
        for spot in &mut self.spots.items {
            spot.is_taken = false;
        }
        for side in self.sides.iter_mut().flat_map(|sides| &mut sides.items) {
            side.barrier = None;
        }
        for obstacle in self.obstacles.values() {
            if obstacle.is_open == Some(true) {
                continue;
            }
            for &tile in &obstacle.tiles {
                if let Some(index) = self.index_of(tile) {
                    self.spots.items[index].is_taken = true;
                }
            }
            for &(edge, foot) in &obstacle.edges {
                // Whatever has tiles stands on them, and so a log in a ditch may not stick up at
                // all.
                let own = foot.and_then(|(tile, way)| Some(self.spot(tile)?.toward(way)));
                let sides = &mut self.sides[edge.axis];
                let range = sides.range(edge.x, edge.y);
                let side = sides.items[range]
                    .iter_mut()
                    .find(|side| side.level == edge.level);
                if let Some(side) = side {
                    let depth = own.map_or(0, |own| side.surface - own);
                    side.add(obstacle.height - depth, obstacle.crossable);
                }
            }
        }
    }
}

impl Side {
    /// Put one more obstacle on this edge.
    fn add(&mut self, height: i32, crossable: bool) {
        let before = self.barrier.unwrap_or(Barrier {
            height: 0,
            crossable: true,
        });
        self.barrier = Some(Barrier {
            height: before.height.max(height),
            crossable: before.crossable && crossable,
        });
    }
}

impl Obstacle {
    fn new(data: &ObstacleData) -> Self {
        let around = data.tiles.iter().flat_map(|&tile| {
            DIRECTIONS
                .into_iter()
                .filter(move |&(dx, dy)| !data.tiles.contains(&tile.beside(dx, dy)))
                .map(move |(dx, dy)| (Edge::beside(tile, dx, dy), Some((tile, (dx, dy)))))
        });
        Self {
            height: data.height,
            crossable: data.crossable,
            is_open: data.starts_open,
            tiles: data.tiles.clone(),
            edges: data
                .edge
                .map(|edge| (edge, None))
                .into_iter()
                .chain(around)
                .collect(),
        }
    }
}

fn check_rules(rules: &Rules) -> Result<(), BadMapError> {
    for (name, cost) in [
        ("step_cost", rules.step_cost),
        ("diagonal_cost", rules.diagonal_cost),
        ("vault_cost", rules.vault_cost),
    ] {
        check((1..=HIGHEST_COST).contains(&cost), || {
            format!("The rules cannot have a {name} of {cost}.")
        })?;
    }
    for (name, height, lowest) in [
        ("easy_step", rules.easy_step, 0),
        ("highest_step", rules.highest_step, rules.easy_step),
        ("eye_height", rules.eye_height, 1),
        ("lean_height", rules.lean_height, 1),
        ("rubble_height", rules.rubble_height, 1),
    ] {
        check((lowest..=GREATEST_HEIGHT).contains(&height), || {
            format!("The rules cannot have a {name} of {height}.")
        })?;
    }
    Ok(())
}

fn check_tiles(data: &MapData) -> Result<(), BadMapError> {
    let (width, height) = (data.width, data.height);
    let sides = 0..=LONGEST_SIDE;
    check(sides.contains(&width) && sides.contains(&height), || {
        format!("A map cannot be {width} by {height} tiles.")
    })?;
    let count = data.tiles.len();
    check(count <= MOST_TILES, || {
        format!("A map cannot have {count} tiles.")
    })?;
    let mut letters = BTreeSet::new();
    for terrain in &data.terrain {
        let (letter, cost) = (terrain.letter, terrain.cost);
        check(letters.insert(letter), || {
            format!("The map has two kinds of terrain called {letter:?}.")
        })?;
        check(cost <= HIGHEST_COST, || {
            format!("The terrain {letter:?} cannot cost {cost}.")
        })?;
    }
    let mut known = BTreeSet::new();
    for tile in &data.tiles {
        let at: (i32, i32, i32) = tile.at.into();
        let is_inside = (0..width).contains(&at.0)
            && (0..height).contains(&at.1)
            && (0..=HIGHEST_LEVEL).contains(&at.2);
        check(known.insert(tile.at), || {
            format!("The map has two tiles at {at:?}.")
        })?;
        check(is_inside, || {
            format!("The tile at {at:?} is outside the map.")
        })?;
        check(letters.contains(&tile.terrain), || {
            format!(
                "The tile at {at:?} has the unknown terrain {:?}.",
                tile.terrain
            )
        })?;
        let heights = -GREATEST_HEIGHT..=GREATEST_HEIGHT;
        check(heights.contains(&tile.height), || {
            format!("The tile at {at:?} cannot be {} high.", tile.height)
        })?;
        let is_even = (0..=GREATEST_HEIGHT).contains(&tile.rise) && tile.rise % 2 == 0;
        check(is_even && tile.up < DIRECTIONS.len(), || {
            format!(
                "The tile at {at:?} cannot rise by {} toward direction {}.",
                tile.rise, tile.up
            )
        })?;
    }
    Ok(())
}

/// Check what stands on the tiles and connects them.
fn check_the_rest(data: &MapData) -> Result<(), BadMapError> {
    let tiles: BTreeSet<Position> = data.tiles.iter().map(|tile| tile.at).collect();
    let mut doors = BTreeMap::new();
    for obstacle in &data.obstacles {
        let id = obstacle.id;
        let is_door = obstacle.starts_open.is_some();
        check(doors.insert(id, is_door).is_none(), || {
            format!("The map has two obstacles with the ID {id}.")
        })?;
        check((0..=GREATEST_HEIGHT).contains(&obstacle.height), || {
            format!("Obstacle {id} cannot be {} high.", obstacle.height)
        })?;
        check(obstacle.edge.is_some() == obstacle.tiles.is_empty(), || {
            format!("Obstacle {id} has to be either on an edge or on tiles.")
        })?;
        check(!is_door || obstacle.edge.is_some(), || {
            format!("Obstacle {id} is a door, so it has to be on an edge.")
        })?;
        let is_on_map = obstacle.tiles.iter().all(|tile| tiles.contains(tile))
            && obstacle.edge.is_none_or(|edge| {
                (0..=data.width).contains(&edge.x)
                    && (0..=data.height).contains(&edge.y)
                    && (0..=HIGHEST_LEVEL).contains(&edge.level)
                    && edge.axis <= NORTH_EDGE
            });
        check(is_on_map, || {
            format!("Obstacle {id} is in a place that is not on the map.")
        })?;
    }
    for (number, link) in data.links.iter().enumerate() {
        check(tiles.contains(&link.a) && tiles.contains(&link.b), || {
            format!("Link {number} leads to a place that is not on the map.")
        })?;
        check(link.cost <= HIGHEST_COST, || {
            format!("Link {number} cannot cost {}.", link.cost)
        })?;
    }
    for structure in &data.structures {
        let name = &structure.name;
        let is_on_map = structure.tiles.iter().all(|tile| tiles.contains(tile))
            && structure.obstacles.iter().all(|id| doors.contains_key(id));
        check(is_on_map, || {
            format!("The building {name:?} has parts that are not on the map.")
        })?;
        let supports = &structure.supports;
        check(
            supports.iter().all(|id| doors.get(id) == Some(&false)),
            || format!("The building {name:?} has a support that is a door or not on the map."),
        )?;
    }
    Ok(())
}
