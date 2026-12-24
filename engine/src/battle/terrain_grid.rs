//! The current state of a map: its tiles, and the obstacles on and between them.
//!
//! Sight, cover and the way across an edge depend on the obstacles on that edge. A crate is on the
//! four edges around its tile, so walls and crates share one set of rules. Nobody can stand on a
//! tile that an obstacle stands on.
//!
//! Ladders and stairs name tiles by their numbers. A tile's number is its place in
//! [`TerrainGrid::spots`], counted from 0. The numbers change when a building collapses.
//!
//! `docs/adr/0004-map-format.md` says why a tile does not know what stands on it, and what else we
//! could have done.
#![expect(
    clippy::indexing_slicing,
    reason = "The indexes are made here, or `new` has checked them, or a caller got them from here"
)]

use std::cmp::Reverse;
use std::collections::{BTreeMap, BTreeSet};
use std::fmt;
use std::mem;
use std::ops::Range;

use crate::errors::{BadMapError, check};
use crate::events::TeamId;
use crate::map_data::{
    DIRECTIONS, Edge, Link, MapData, NORTH_EDGE, ObstacleData, Position, Structure, Tile,
    UNBREAKABLE, WEST_EDGE,
};
use crate::rules::{GREATEST_HEIGHT, HIGHEST_CHANCE, HIGHEST_COST, HIGHEST_HP, Rules, check_rules};

// These limits are far beyond any map we want. A sum that does not fit into its type stops the sim
// engine with a panic. With these limits, all later sums fit.
const MOST_TILES: usize = 1_000_000;
const LONGEST_SIDE: i32 = 2_000;
const HIGHEST_LEVEL: i32 = 1_000;

/// A tile, with what the rest of the map says about it at the moment.
#[derive(Clone, Debug)]
pub struct Spot {
    tile: Tile,
    is_passable: bool,
    cost: u32,
    /// Whether an obstacle stands on it. It says nothing about units.
    is_taken: bool,
    /// Where ladders and stairs lead from here, by number in the list of spots, and their costs.
    links: Vec<(usize, u32)>,
}

impl Spot {
    #[must_use]
    pub const fn position(&self) -> Position {
        self.tile.at
    }

    /// Return what its terrain adds to the cost of a step.
    #[must_use]
    pub const fn cost(&self) -> u32 {
        self.cost
    }

    /// List where ladders and stairs lead from here, in the order of the map's list.
    ///
    /// Each has the number of the tile at its other end, for [`TerrainGrid::numbered`], and its
    /// cost.
    #[must_use]
    pub fn links(&self) -> &[(usize, u32)] {
        &self.links
    }

    /// Say whether its ground or floor is something people can stand on, even if an obstacle is in
    /// the way there.
    #[must_use]
    pub const fn is_passable(&self) -> bool {
        self.is_passable
    }

    /// Say whether people can stand here: on this terrain, and without an obstacle on it.
    ///
    /// The map does not know the units, so somebody may be there already.
    #[must_use]
    pub const fn is_standable(&self) -> bool {
        self.is_passable && !self.is_taken
    }

    /// Return how high somebody on this tile stands.
    #[must_use]
    pub const fn middle(&self) -> i32 {
        self.tile.height + self.tile.rise / 2
    }

    /// Return how high the surface is at a side or a corner, named by the way to it from the
    /// middle. Both numbers of that way are from -1 to 1, as in [`DIRECTIONS`].
    #[must_use]
    pub const fn toward(&self, (dx, dy): (i32, i32)) -> i32 {
        // The sum below would give the same. Most tiles are flat, and lines of sight ask this for
        // every tile that they pass.
        if self.tile.rise == 0 {
            return self.tile.height;
        }
        // What is in the brackets below is 1 on the high side and at both of its corners, -1 on the
        // low side and at its corners, and 0 in the middle and on the other two sides. A tile that
        // rises by 4 to the east, (1, 0), is 2 above its middle at the northeast corner, (1, -1).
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
    /// What is in the way there, and None when nothing is.
    pub barrier: Option<Barrier>,
}

/// What all obstacles on one edge add up to. An open door is not part of it.
#[derive(Clone, Copy, Debug)]
pub struct Barrier {
    /// How far up it blocks sight, counted from the `surface` of its [`Side`]. It is 0 for
    /// something people can see through, and for something in a ditch that does not stick out.
    pub height: i32,
    /// Whether people can get across all of them.
    pub crossable: bool,
}

/// An obstacle that is still there.
#[derive(Clone, Debug)]
pub struct Obstacle {
    data: ObstacleData,
    hp: i32,
    is_open: Option<bool>,
    /// Every edge where it is in the way. For an obstacle on tiles, those are its outer sides, each
    /// with its [`Foot`]. For one on an edge, there is no foot.
    edges: Vec<(Edge, Option<Foot>)>,
}

/// The tile that an obstacle stands on beside one of its edges, and the way from the middle of that
/// tile to the edge.
type Foot = (Position, (i32, i32));

/// A building that still stands.
#[derive(Clone, Debug)]
pub struct Building {
    structure: Structure,
    pending_collapse: Option<PendingCollapse>,
}

/// What is known of a building that is about to collapse.
///
/// Everybody is told when it falls. Who caused it is a secret of the battle, and a bot that wants to
/// know does not compile:
///
/// ```compile_fail,E0624
/// use xpired_engine::battle::team_view::TeamView;
///
/// fn peek(view: &TeamView<'_>) -> Option<u32> {
///     let building = view.grid().buildings().get(&0)?;
///     building.pending_collapse().map(|pending| pending.caused_by())
/// }
/// ```
///
/// This is the same without the secret, and it does compile:
///
/// ```
/// use xpired_engine::battle::team_view::TeamView;
/// use xpired_engine::events::TeamId;
///
/// fn look(view: &TeamView<'_>) -> Option<TeamId> {
///     let building = view.grid().buildings().get(&0)?;
///     building.pending_collapse().map(|pending| pending.falls_after_turn_of())
/// }
/// ```
#[derive(Clone, Copy)]
pub struct PendingCollapse {
    falls_after_turn_of: TeamId,
    caused_by: u32,
}

impl PendingCollapse {
    pub(super) const fn new(falls_after_turn_of: TeamId, caused_by: u32) -> Self {
        Self {
            falls_after_turn_of,
            caused_by,
        }
    }

    /// Return the team at the end of whose next turn it comes down. If that team is moving now, it
    /// comes down at the end of this turn.
    #[must_use]
    pub const fn falls_after_turn_of(self) -> TeamId {
        self.falls_after_turn_of
    }

    pub(super) const fn caused_by(self) -> u32 {
        self.caused_by
    }
}

/// This leaves out who caused it, because everybody can print the map.
impl fmt::Debug for PendingCollapse {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.debug_struct("PendingCollapse")
            .field("falls_after_turn_of", &self.falls_after_turn_of)
            .finish_non_exhaustive()
    }
}

/// Things at places on the map, sorted by X, then Y, then level.
///
/// All of them are in one list, `items`. A place can have none, one or several, such as the floors
/// of a house, and `starts` says where they are. Take a map of 2 by 2 tiles with A and B above each
/// other at (0, 0), nothing at (0, 1), C at (1, 0) and D at (1, 1):
///
/// - `items` is A, B, C, D.
/// - `starts` is 0, 2, 2, 3, 4.
///
/// The places have the numbers 0 to 3, column by column. What is at place 2 goes from `starts[2]`
/// to `starts[3]`, which is only C. The 4 at the end is there so that the last place has an end
/// too. Finding a place takes a multiplication and two lookups, and no search as in a tree. This
/// way to store a table with gaps is known as "compressed sparse row". It takes 8 bytes for each
/// place, also for an empty one.
#[derive(Clone, Debug)]
struct Columns<T> {
    width: usize,
    height: usize,
    starts: Vec<usize>,
    items: Vec<T>,
}

impl<T> Columns<T> {
    /// Everything has to be inside of `width` and `height`.
    #[expect(
        clippy::expect_used,
        clippy::panic,
        reason = "`TerrainGrid::new` refuses such a map, and anything that is outside of it"
    )]
    fn new(width: i32, height: i32, items: impl IntoIterator<Item = (Position, T)>) -> Self {
        let [width, height] =
            [width, height].map(|side| usize::try_from(side).expect("A map has a side below 0."));
        let mut columns = Self {
            width,
            height,
            starts: vec![0; width * height + 1],
            items: Vec::new(),
        };
        let mut sorted: Vec<(usize, i32, T)> = items
            .into_iter()
            .map(|(at, item)| {
                let Some(place) = columns.place(at.x, at.y) else {
                    panic!("{at:?} is outside of a table of {width} by {height} places.")
                };
                (place, at.level, item)
            })
            .collect();
        // Things at the same place and level stay in the order they came in.
        sorted.sort_by_key(|&(place, level, _)| (place, level));
        // First count the things at each place, one further to the right. In the example, that
        // gives 0, 2, 0, 1, 1. Then add up from the left, and each count turns into a start.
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

    fn place(&self, x: i32, y: i32) -> Option<usize> {
        let (x, y) = (usize::try_from(x).ok()?, usize::try_from(y).ok()?);
        (x < self.width && y < self.height).then_some(x * self.height + y)
    }

    fn range(&self, x: i32, y: i32) -> Range<usize> {
        self.place(x, y)
            .map_or(0..0, |place| self.starts[place]..self.starts[place + 1])
    }
}

/// The current state of a map. Doors move, obstacles break and buildings can collapse.
#[derive(Clone, Debug)]
pub struct TerrainGrid {
    rules: Rules,
    width: i32,
    height: i32,
    spots: Columns<Spot>,
    /// The west edges and then the north edges. An `axis` is the place in this list.
    sides: [Columns<Side>; 2],
    obstacles: BTreeMap<u32, Obstacle>,
    /// Which obstacles are on each edge, as a level and an ID, by axis like `sides`. Those on one
    /// edge are in the order of their IDs.
    ///
    /// This is worked out only when the tiles change. An obstacle that was destroyed since then is
    /// still in here, and no longer in `obstacles`.
    owners: [Columns<(i32, u32)>; 2],
    links: Vec<Link>,
    buildings: BTreeMap<usize, Building>,
}

impl TerrainGrid {
    /// Set up a map as it is at the start of a battle.
    ///
    /// # Errors
    ///
    /// Returns what is wrong when the map or the rules contradict themselves, or have numbers far
    /// larger than any we want.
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
            // `measure` fills everything that is empty here.
            sides: [Columns::new(0, 0, []), Columns::new(0, 0, [])],
            obstacles: data
                .obstacles
                .iter()
                .map(|obstacle| (obstacle.id, Obstacle::new(obstacle)))
                .collect(),
            owners: [Columns::new(0, 0, []), Columns::new(0, 0, [])],
            links: data.links.clone(),
            buildings: data
                .structures
                .iter()
                .map(|structure| Building {
                    structure: structure.clone(),
                    pending_collapse: None,
                })
                .enumerate()
                .collect(),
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

    /// Return a tile by its number in the list of spots, as [`index_of`](Self::index_of) and
    /// [`Spot::links`] give it. A number without a tile stops the program.
    #[must_use]
    pub fn numbered(&self, index: usize) -> &Spot {
        &self.spots.items[index]
    }

    /// List the tiles at a place, from the lowest level up. There are none outside the map.
    #[must_use]
    pub fn column(&self, x: i32, y: i32) -> &[Spot] {
        &self.spots.items[self.spots.range(x, y)]
    }

    /// List the tiles whose squared distance from a place is at most `limit`, in the order of their
    /// positions. Levels do not count for the distance, so tiles on every level are in the list.
    pub fn spots_near(&self, center: Position, limit: u64) -> impl Iterator<Item = &Spot> {
        let reach = u32::try_from(limit.isqrt()).unwrap_or(u32::MAX);
        let nearby = move |middle: i32, end: i32| {
            let last = middle.saturating_add_unsigned(reach).min(end - 1);
            middle.saturating_sub_unsigned(reach).max(0)..=last
        };
        let rows = nearby(center.y, self.height);
        nearby(center.x, self.width)
            .flat_map(move |x| rows.clone().map(move |y| (x, y)))
            .filter(move |&(x, y)| center.distance_squared(Position { x, y, level: 0 }) <= limit)
            .flat_map(|(x, y)| self.column(x, y))
    }

    /// Return the number of a tile in the list of spots, or None when there is no tile.
    #[must_use]
    pub fn index_of(&self, tile: Position) -> Option<usize> {
        self.spots
            .range(tile.x, tile.y)
            .find(|&index| self.spots.items[index].tile.at.level == tile.level)
    }

    /// Return the tile at a position, or None when there is none.
    #[must_use]
    pub fn spot(&self, tile: Position) -> Option<&Spot> {
        self.index_of(tile).map(|index| &self.spots.items[index])
    }

    /// Say whether there is a tile here that somebody can stand on. The map does not know the
    /// units, so somebody may be there already.
    #[must_use]
    pub fn is_standable(&self, tile: Position) -> bool {
        self.spot(tile).is_some_and(Spot::is_standable)
    }

    /// List what is on an edge, on every level from the lowest up. The level of `edge` does not
    /// matter.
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

    /// List everything that is still there, in the order of the IDs.
    pub fn obstacles(&self) -> impl Iterator<Item = &Obstacle> {
        self.obstacles.values()
    }

    /// Return an obstacle, or None when it is gone or was never there.
    #[must_use]
    pub fn obstacle(&self, id: u32) -> Option<&Obstacle> {
        self.obstacles.get(&id)
    }

    /// Return an obstacle that has to be there. For an ID from outside, use
    /// [`obstacle`](Self::obstacle).
    #[expect(
        clippy::panic,
        reason = "Whoever calls this has just got the ID from this map"
    )]
    pub(crate) fn standing(&self, id: u32) -> &Obstacle {
        let Some(obstacle) = self.obstacle(id) else {
            panic!("Obstacle {id} has to be there, and is not.")
        };
        obstacle
    }

    /// List what is in the way on an edge, in the order of the IDs. An open door is not.
    pub fn standing_on(&self, edge: Edge) -> impl Iterator<Item = &ObstacleData> {
        self.all_on(edge)
            .filter(|obstacle| obstacle.is_open != Some(true))
            .map(Obstacle::data)
    }

    /// List everything on an edge, open doors too, in the order of the IDs.
    pub fn all_on(&self, edge: Edge) -> impl Iterator<Item = &Obstacle> {
        let owners = &self.owners[edge.axis];
        owners.items[owners.range(edge.x, edge.y)]
            .iter()
            .filter(move |(level, _)| *level == edge.level)
            .filter_map(|(_, id)| self.obstacles.get(id))
    }

    /// List the buildings that still stand, by their number in the map's list, counted from 0.
    #[must_use]
    pub const fn buildings(&self) -> &BTreeMap<usize, Building> {
        &self.buildings
    }

    /// Return the tiles of every building that is about to collapse, also those on its roof.
    #[must_use]
    pub fn unsafe_tiles(&self) -> BTreeSet<Position> {
        self.buildings
            .values()
            .filter(|building| building.pending_collapse.is_some())
            .flat_map(|building| building.structure.tiles.iter().copied())
            .collect()
    }

    /// Remove an obstacle, whatever its toughness is, and say whether it was there.
    pub fn destroy(&mut self, obstacle: u32) -> bool {
        let was_there = self.obstacles.remove(&obstacle).is_some();
        if was_there {
            self.place_obstacles();
        }
        was_there
    }

    /// Return a copy of this map as it would be if the obstacles with these IDs were gone.
    #[must_use]
    pub fn without(&self, obstacles: &[u32]) -> Self {
        let mut other = self.clone();
        for id in obstacles {
            other.obstacles.remove(id);
        }
        other.place_obstacles();
        other
    }

    /// Damage an obstacle, remove it when it has nothing left, and return what it has left. This
    /// does not look at its toughness.
    ///
    /// Returns None when it was gone already.
    pub fn damage(&mut self, obstacle: u32, amount: i32) -> Option<i32> {
        let hit = self.obstacles.get_mut(&obstacle)?;
        hit.hp = hit.hp.saturating_sub(amount).max(0);
        let left = hit.hp;
        if left == 0 {
            self.destroy(obstacle);
        }
        Some(left)
    }

    /// Open a closed door or close an open one, and say whether it is open now. This does not look
    /// at what is in the way, as [`can_swing`](Self::can_swing) does.
    ///
    /// Returns None when there is no such door.
    pub fn use_door(&mut self, door: u32) -> Option<bool> {
        let is_open = self.obstacles.get_mut(&door)?.is_open.as_mut()?;
        *is_open = !*is_open;
        let now = *is_open;
        self.place_obstacles();
        Some(now)
    }

    /// Say whether a door has room to move: nobody and no obstacle is on the tile it swings into.
    ///
    /// `is_taken` says whether somebody is on a tile. The answer is no for something that is not a
    /// door, and for a door that is gone.
    pub fn can_swing<Taken>(&self, door: u32, is_taken: Taken) -> bool
    where
        Taken: Fn(Position) -> bool,
    {
        self.obstacles.get(&door).is_some_and(|door| {
            door.is_open.is_some() && {
                let space = door.space();
                self.is_standable(space) && !is_taken(space)
            }
        })
    }

    /// List the doors on the sides of a tile, open or closed, in the order of their IDs.
    #[must_use]
    pub fn doors_beside(&self, tile: Position) -> Vec<u32> {
        if self.spot(tile).is_none() {
            return Vec::new();
        }
        let mut doors: Vec<u32> = DIRECTIONS
            .into_iter()
            .flat_map(|(dx, dy)| self.all_on(Edge::beside(tile, dx, dy)))
            .filter(|obstacle| obstacle.is_open.is_some())
            .map(|door| door.data.id)
            .collect();
        doors.sort_unstable();
        doors
    }

    /// List the doors somebody has to open for a step from a tile to another, in the order of their
    /// IDs. There are none unless the two share an edge, so a diagonal step has none.
    #[must_use]
    pub fn closed_doors_between(&self, tile: Position, beside: Position) -> Vec<u32> {
        if self.spot(tile).is_none() {
            return Vec::new();
        }
        DIRECTIONS
            .into_iter()
            .filter(|&(dx, dy)| tile.beside(dx, dy) == beside)
            .flat_map(|(dx, dy)| self.standing_on(Edge::beside(tile, dx, dy)))
            .filter(|obstacle| obstacle.starts_open.is_some())
            .map(|door| door.id)
            .collect()
    }

    /// Take note of the buildings that have too few supports left to stand, and list the numbers of
    /// the new ones from the lowest up.
    pub(super) fn weaken(&mut self, pending: PendingCollapse) -> Vec<usize> {
        let mut weakened = Vec::new();
        for (&number, building) in &mut self.buildings {
            let supports = building.structure.supports.iter();
            let left = supports.filter(|id| self.obstacles.contains_key(id));
            if building.pending_collapse.is_none() && left.count() < building.structure.needs {
                building.pending_collapse = Some(pending);
                weakened.push(number);
            }
        }
        weakened
    }

    /// Return where somebody lands who falls: the nearest free tile on the level of the next
    /// surface below. `is_taken` says whether somebody is on a tile.
    ///
    /// When there is no free tile on that level, it is one on the next lower level, and so on. Of
    /// two that are equally near, the first one by position counts. Returns None when there is no
    /// free tile at all.
    pub fn landing<Taken>(&self, from: Position, is_taken: Taken) -> Option<Position>
    where
        Taken: Fn(Position) -> bool,
    {
        let column = self.column(from.x, from.y).iter();
        let levels = column.map(|spot| spot.tile.at.level);
        let below = levels
            .filter(|&level| level < from.level)
            .max()
            .unwrap_or(0);
        self.spots()
            .iter()
            .filter(|spot| spot.is_standable())
            .map(Spot::position)
            .filter(|&tile| tile.level <= below && !is_taken(tile))
            .min_by_key(|&tile| (Reverse(tile.level), from.distance_squared(tile), tile))
    }

    /// Bring down a building, by its number in the map's list.
    ///
    /// Its tiles above the ground level are gone, with the ladders and stairs to them, and so are
    /// its obstacles. Supports that still stood become rubble. The answer lists that rubble in the
    /// order of the IDs, or is None if the building was gone.
    pub fn collapse(&mut self, building: usize) -> Option<Vec<ObstacleData>> {
        let building = self.buildings.remove(&building)?.structure;
        for id in &building.obstacles {
            if !building.supports.contains(id) {
                self.obstacles.remove(id);
            }
        }
        let supports: BTreeSet<u32> = building.supports.into_iter().collect();
        let mut rubble = Vec::new();
        for id in supports {
            if let Some(support) = self.obstacles.get_mut(&id) {
                support.fall_apart(&self.rules);
                rubble.push(support.data.clone());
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
        Some(rubble)
    }

    /// Work out everything that follows from the tiles, and place the obstacles on them.
    ///
    /// The order matters. Each step uses what the ones before it have found.
    fn measure(&mut self, spots: impl IntoIterator<Item = Spot>) {
        let spots = spots.into_iter().map(|spot| (spot.tile.at, spot));
        self.spots = Columns::new(self.width, self.height, spots);
        self.sides = [WEST_EDGE, NORTH_EDGE].map(|axis| self.find_sides(axis));
        self.owners = [WEST_EDGE, NORTH_EDGE].map(|axis| self.find_owners(axis));
        self.connect_links();
        self.place_obstacles();
    }

    /// Work out how high the surfaces are at every west or north edge, without the obstacles.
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
            // Every tile lists the edge on its west or north side. The one on its other side
            // belongs to the next tile, or to this one if there is no next tile.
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
    /// two that are equally near, the one whose position comes first counts. Without any such tile,
    /// the edge is left out.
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

    fn find_owners(&self, axis: usize) -> Columns<(i32, u32)> {
        let owners = self.obstacles.iter().flat_map(|(&id, obstacle)| {
            let edges = obstacle.edges.iter().map(|&(edge, _)| edge);
            edges.filter(|edge| edge.axis == axis).map(move |edge| {
                let place = Position {
                    x: edge.x,
                    y: edge.y,
                    level: edge.level,
                };
                (place, (edge.level, id))
            })
        });
        Columns::new(self.width + 1, self.height + 1, owners)
    }

    #[expect(
        clippy::panic,
        reason = "`new` refuses a link to nowhere, and `collapse` removes those to tiles that go"
    )]
    fn connect_links(&mut self) {
        for spot in &mut self.spots.items {
            spot.links.clear();
        }
        for link in &self.links {
            let (Some(a), Some(b)) = (self.index_of(link.a), self.index_of(link.b)) else {
                panic!(
                    "The {} from {:?} to {:?} has an end without a tile.",
                    link.kind, link.a, link.b
                )
            };
            self.spots.items[a].links.push((b, link.cost));
            self.spots.items[b].links.push((a, link.cost));
        }
    }

    /// Work out which tiles are taken, and what is in the way on every edge.
    ///
    /// This starts over whenever an obstacle or a door changes. A [`Barrier`] keeps only the
    /// highest of the obstacles on its edge, so nobody could tell from it what is left when one of
    /// them goes.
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
            for &tile in &obstacle.data.tiles {
                if let Some(index) = self.index_of(tile) {
                    self.spots.items[index].is_taken = true;
                }
            }
            for &(edge, foot) in &obstacle.edges {
                // An obstacle on an edge stands on the higher of the two surfaces. One on tiles
                // stands on its own tile, which can be lower than the edge by `depth`. A log of
                // height 4 in a ditch that is 4 deep does not stick out at all.
                let own = foot.and_then(|(tile, way)| Some(self.spot(tile)?.toward(way)));
                let sides = &mut self.sides[edge.axis];
                let range = sides.range(edge.x, edge.y);
                let side = sides.items[range]
                    .iter_mut()
                    .find(|side| side.level == edge.level);
                if let Some(side) = side {
                    let depth = own.map_or(0, |own| side.surface - own);
                    side.add(obstacle.data.height - depth, obstacle.data.crossable);
                }
            }
        }
    }
}

impl Side {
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

impl Building {
    /// Return what belonged to it at the start of the battle. Some of that may be gone.
    #[must_use]
    pub const fn structure(&self) -> &Structure {
        &self.structure
    }

    /// Return when it falls, if it is about to.
    #[must_use]
    pub const fn pending_collapse(&self) -> Option<PendingCollapse> {
        self.pending_collapse
    }
}

impl Obstacle {
    /// Return what it is made of. The `hp` in there is what it had at first, and not what it has
    /// now.
    #[must_use]
    pub const fn data(&self) -> &ObstacleData {
        &self.data
    }

    /// Return how much damage it can still take.
    #[must_use]
    pub const fn hp(&self) -> i32 {
        self.hp
    }

    /// Say whether a door is open, or return None for everything that is not a door.
    #[must_use]
    pub const fn is_open(&self) -> Option<bool> {
        self.is_open
    }

    /// Return the tile that a door swings into. This has to be a door.
    #[expect(
        clippy::panic,
        reason = "`TerrainGrid::new` refuses a door without such a tile"
    )]
    fn space(&self) -> Position {
        let Some(space) = self.data.swings_into else {
            panic!("Obstacle {} swings into no tile.", self.data.id)
        };
        space
    }

    fn fall_apart(&mut self, rules: &Rules) {
        "rubble".clone_into(&mut self.data.kind);
        self.data.height = rules.rubble_height;
        self.data.crossable = true;
        self.data.cover = rules.low_cover;
        self.data.hp = rules.rubble_hp;
        self.data.toughness = rules.rubble_toughness;
        self.data.glass = false;
        self.hp = rules.rubble_hp;
    }

    fn new(data: &ObstacleData) -> Self {
        // Only the outer sides count. The edges between two tiles of the same obstacle are inside
        // it.
        let around = data.tiles.iter().flat_map(|&tile| {
            DIRECTIONS
                .into_iter()
                .filter(move |&(dx, dy)| !data.tiles.contains(&tile.beside(dx, dy)))
                .map(move |(dx, dy)| (Edge::beside(tile, dx, dy), Some((tile, (dx, dy)))))
        });
        Self {
            data: data.clone(),
            hp: data.hp,
            is_open: data.starts_open,
            edges: data
                .edge
                .map(|edge| (edge, None))
                .into_iter()
                .chain(around)
                .collect(),
        }
    }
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

/// Check the obstacles, links and buildings.
fn check_the_rest(data: &MapData) -> Result<(), BadMapError> {
    let tiles: BTreeSet<Position> = data.tiles.iter().map(|tile| tile.at).collect();
    // The IDs of all obstacles, and whether each is a door.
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
        let least_hp = i32::from(obstacle.toughness != UNBREAKABLE);
        for (name, value, lowest, highest) in [
            ("cover", obstacle.cover, 0, HIGHEST_CHANCE),
            ("hp", obstacle.hp, least_hp, HIGHEST_HP),
            ("toughness", obstacle.toughness, 0, UNBREAKABLE),
        ] {
            check((lowest..=highest).contains(&value), || {
                format!("Obstacle {id} cannot have a {name} of {value}.")
            })?;
        }
        check(obstacle.edge.is_some() == obstacle.tiles.is_empty(), || {
            format!("Obstacle {id} has to be either on an edge or on tiles.")
        })?;
        let own_tiles: BTreeSet<&Position> = obstacle.tiles.iter().collect();
        check(own_tiles.len() == obstacle.tiles.len(), || {
            format!("Obstacle {id} is on the same tile twice.")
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
        check(swings_well(obstacle, &tiles), || {
            format!(
                "Obstacle {id} has to swing into a tile beside its edge if it is a door, and only then."
            )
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
            && structure.obstacles.iter().all(|id| doors.contains_key(id))
            && structure.links.iter().all(|&link| link < data.links.len());
        check(is_on_map, || {
            format!("The building {name:?} has parts that are not on the map.")
        })?;
        let supports = &structure.supports;
        check(
            supports.iter().all(|id| doors.get(id) == Some(&false)),
            || format!("The building {name:?} has a support that is a door or not on the map."),
        )?;
        let count = supports.iter().collect::<BTreeSet<_>>().len();
        check(count == supports.len(), || {
            format!("The building {name:?} has the same support twice.")
        })?;
        check(structure.needs <= count, || {
            format!(
                "The building {name:?} cannot need {} of {count} supports.",
                structure.needs
            )
        })?;
    }
    Ok(())
}

/// Say whether a door swings into a tile on one side of its edge, and anything else into none.
fn swings_well(obstacle: &ObstacleData, tiles: &BTreeSet<Position>) -> bool {
    let (Some(_), Some(edge)) = (obstacle.starts_open, obstacle.edge) else {
        return obstacle.starts_open.is_none() && obstacle.swings_into.is_none();
    };
    let Edge { x, y, level, axis } = edge;
    let after = Position { x, y, level };
    let before = if axis == WEST_EDGE {
        after.beside(-1, 0)
    } else {
        after.beside(0, -1)
    };
    obstacle
        .swings_into
        .is_some_and(|tile| (tile == after || tile == before) && tiles.contains(&tile))
}
