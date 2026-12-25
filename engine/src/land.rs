//! A map while it is being laid out, with the tools for that.
//!
//! Everything is laid out with the soldiers at the bottom and the aliens at the top. The finished
//! map is turned afterwards.

use std::cmp::Reverse;
use std::collections::{BTreeMap, BTreeSet, BinaryHeap};
use std::iter::successors;

use crate::data::{Game, GeneratorError, Place, Theme};
use crate::drawing::{Drawing, NOTHING, Square, is_odd};
use crate::map_data::DIRECTIONS;
use crate::seeded_random::SeededRandom;
use crate::to_map::{JOINT, LADDER, LEVEL};

pub const CROPS: char = ',';
pub const WATER: char = '~';
/// In the ground of a place, a tile that keeps the ground of the land.
const SAME: char = ' ';

/// A rectangle of tiles. The right and bottom ones are still part of it.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct Area {
    pub left: i32,
    pub top: i32,
    pub right: i32,
    pub bottom: i32,
}

impl Area {
    /// Return how many tiles are between two areas. It is 0 when they touch, even if only at a
    /// corner, and below 0 when they overlap.
    #[must_use]
    pub fn gap(self, other: Self) -> i32 {
        // Next to each other, one of the two differences is how far the areas are apart and the
        // other one is below 0, so only the larger one counts. The same goes for up and down. From
        // column 3 to column 5 the difference is 2, but only one tile is in between, so 1 is taken
        // off.
        let across = (self.left - other.right).max(other.left - self.right);
        let down = (self.top - other.bottom).max(other.top - self.bottom);
        across.max(down) - 1
    }

    #[must_use]
    pub fn contains(self, (x, y): Square) -> bool {
        (self.left..=self.right).contains(&x) && (self.top..=self.bottom).contains(&y)
    }

    /// Return this area with a border of so many tiles around it.
    #[must_use]
    pub const fn grown(self, border: i32) -> Self {
        Self {
            left: self.left - border,
            top: self.top - border,
            right: self.right + border,
            bottom: self.bottom + border,
        }
    }

    /// List the tiles inside, row by row.
    pub fn tiles(self) -> impl Iterator<Item = Square> {
        (self.top..=self.bottom).flat_map(move |y| (self.left..=self.right).map(move |x| (x, y)))
    }
}

/// A place that stands on the land.
#[derive(Clone, Debug)]
pub struct Site<'data> {
    /// The key of the place in [`Game::places`].
    pub key: &'data str,
    /// The place, turned the way it faces.
    pub place: Place,
    pub area: Area,
}

impl Site<'_> {
    /// Return the tiles under its roof.
    #[must_use]
    pub fn covered(&self) -> BTreeSet<Square> {
        let (left, top) = (self.area.left, self.area.top);
        self.place
            .roof
            .letters()
            .filter(|&(_, letter)| letter != NOTHING)
            .map(|((x, y), _)| (left + x, top + y))
            .collect()
    }
}

/// The land so far.
#[derive(Debug)]
pub struct Land<'data> {
    pub data: &'data Game,
    pub theme: &'data Theme,
    pub random: &'data mut SeededRandom,
    pub ground: Drawing,
    pub relief: Drawing,
    /// What stands on the land, with edges.
    pub marks: Drawing,
    /// Tiles that must stay open, such as the ones around a building.
    pub kept: BTreeSet<Square>,
    pub sites: Vec<Site<'data>>,
    /// Straight streets, with the pavement on both sides.
    pub streets: Vec<Area>,
}

impl<'data> Land<'data> {
    pub fn new(
        data: &'data Game,
        theme: &'data Theme,
        random: &'data mut SeededRandom,
        (width, height): (i32, i32),
    ) -> Self {
        Self {
            data,
            theme,
            random,
            ground: Drawing::blank(width, height, theme.ground),
            relief: Drawing::blank(width, height, LEVEL),
            marks: Drawing::blank(2 * width + 1, 2 * height + 1, NOTHING),
            kept: BTreeSet::new(),
            sites: Vec::new(),
            streets: Vec::new(),
        }
    }

    /// Return the place that the map is named after. It has to be built already.
    #[expect(
        clippy::expect_used,
        reason = "`add_main_place` comes first, and there is no map when it fails"
    )]
    pub(crate) fn main_site(&self) -> &Site<'data> {
        self.sites
            .first()
            .expect("The main place is not there yet.")
    }

    #[must_use]
    pub const fn width(&self) -> i32 {
        self.ground.width()
    }

    #[must_use]
    pub const fn height(&self) -> i32 {
        self.ground.height()
    }

    /// List every tile, row by row.
    pub fn tiles(&self) -> impl Iterator<Item = Square> + use<> {
        self.ground.places()
    }

    #[must_use]
    pub fn is_inside(&self, (x, y): Square) -> bool {
        (0..self.width()).contains(&x) && (0..self.height()).contains(&y)
    }

    #[must_use]
    pub fn ground_at(&self, (x, y): Square) -> char {
        self.ground.get(x, y)
    }

    pub fn pave(&mut self, (x, y): Square, letter: char) {
        self.ground.set(x, y, letter);
    }

    /// Return what stands on a tile.
    #[must_use]
    pub fn mark_at(&self, (x, y): Square) -> char {
        // In a drawing with edges, tile X is in column 2X + 1. The even columns are the edges
        // between tiles. Rows work in the same way.
        self.marks.get(2 * x + 1, 2 * y + 1)
    }

    pub fn put(&mut self, (x, y): Square, mark: char) {
        self.marks.set(2 * x + 1, 2 * y + 1, mark);
    }

    /// Return what stands on one side of a tile.
    #[must_use]
    pub fn mark_beside(&self, (x, y): Square, (dx, dy): (i32, i32)) -> char {
        // One place away from a tile is its edge, and two places away is the next tile.
        self.marks.get(2 * x + 1 + dx, 2 * y + 1 + dy)
    }

    pub fn put_beside(&mut self, (x, y): Square, (dx, dy): (i32, i32), mark: char) {
        self.marks.set(2 * x + 1 + dx, 2 * y + 1 + dy, mark);
    }

    /// Say whether something solid may be put on a tile.
    #[must_use]
    pub fn is_free(&self, tile: Square) -> bool {
        let ground = self.ground_at(tile);
        self.is_inside(tile)
            && !self.kept.contains(&tile)
            && (ground == self.theme.ground || ground == CROPS)
            && self.mark_at(tile) == NOTHING
    }

    /// Say whether a tile is part of a straight street, including its pavement.
    #[must_use]
    pub fn is_on_street(&self, tile: Square) -> bool {
        self.streets.iter().any(|street| street.contains(tile))
    }

    /// Set up a place on the land, and keep the tiles around it open.
    pub fn build(&mut self, site: Site<'data>) {
        let (place, area) = (&site.place, site.area);
        self.kept.extend(area.grown(1).tiles());
        for ((x, y), letter) in place.ground.letters() {
            if letter != SAME {
                self.ground.set(area.left + x, area.top + y, letter);
            }
        }
        self.relief.stamp(area.left, area.top, &place.relief);
        for ((column, row), mark) in place.rows.letters() {
            let is_edge = is_odd(column) != is_odd(row);
            let is_corner = !is_odd(column) && !is_odd(row);
            let is_thing = self.data.is_solid(mark) || mark == LADDER;
            // Letters on corners, where four tiles meet, only told `place.py` something about the
            // drawing, such as how high the ground is. A dot on a tile or a corner did too, and
            // only one on an edge is a joint.
            if (is_edge && mark == JOINT) || (!is_corner && is_thing) {
                self.marks
                    .set(2 * area.left + column, 2 * area.top + row, mark);
            }
        }
        self.sites.push(site);
    }

    pub fn chance(&mut self, percent: i32) -> bool {
        self.random.roll(1, 100) <= percent
    }

    /// Pick one of several letters. One that is there twice is twice as likely.
    ///
    /// # Errors
    ///
    /// Returns an error when there are none.
    pub fn pick(&mut self, letters: &[char]) -> Result<char, GeneratorError> {
        pick(self.random, letters).copied()
    }

    /// Roll a price from 1 to 9 for each tile, row by row, so that the cheapest way winds.
    pub fn roughness(&mut self) -> BTreeMap<Square, i32> {
        // The cheapest way winds because a detour over cheap tiles beats a straight line over
        // expensive ones: four tiles for 2 each cost 8, and two for 7 each cost 14.
        self.tiles()
            .map(|tile| (tile, self.random.roll(1, 9)))
            .collect()
    }

    /// Give every tile the price 5, the average of [`Land::roughness`], and roll nothing.
    #[must_use]
    pub fn even_ground(&self) -> BTreeMap<Square, i32> {
        self.tiles().map(|tile| (tile, 5)).collect()
    }
}

/// Pick one of several things. All are equally likely.
///
/// # Errors
///
/// Returns an error when there are none.
#[expect(
    clippy::indexing_slicing,
    reason = "`roll_below` returns less than the length of the list"
)]
pub fn pick<'list, T>(
    random: &mut SeededRandom,
    options: &'list [T],
) -> Result<&'list T, GeneratorError> {
    if options.is_empty() {
        let message = "There is nothing to pick from.";
        return Err(GeneratorError::new(message.to_owned()));
    }
    Ok(&options[roll_below(random, options.len())])
}

/// Roll one of the numbers from 0 to `count` - 1. `count` has to be at least 1.
#[expect(
    clippy::expect_used,
    reason = "A list on a map has at most as many things as the map has tiles"
)]
fn roll_below(random: &mut SeededRandom, count: usize) -> usize {
    // Dice roll an `i32` and a list wants a `usize`. Our lints forbid `as`, which would cut off a
    // number that does not fit without a word.
    i32::try_from(count)
        .and_then(|count| usize::try_from(random.roll(0, count - 1)))
        .expect("A list is too long to roll for a place in it.")
}

/// Put things in a random order.
#[must_use]
pub fn shuffled<T>(random: &mut SeededRandom, items: Vec<T>) -> Vec<T> {
    // This is the Fisher-Yates shuffle. From the last place to the second, each place rolls which
    // of the things that have no place yet it gets, and swaps it in. A thing may stay where it is.
    // For [A, B, C], a roll of 0 for the last place gives [C, B, A], and then only C and B are
    // left. Every order is equally likely, and N things take N - 1 rolls.
    // https://en.wikipedia.org/wiki/Fisher%E2%80%93Yates_shuffle
    let mut order = items;
    for last in (1..order.len()).rev() {
        order.swap(last, roll_below(random, last + 1));
    }
    order
}

/// Find the cheapest way from any of the `starts` to any of the `ends`, without diagonal steps.
///
/// The tiles are listed backward, from the end to the start, and both are part of the list. It is
/// empty when there is no way.
///
/// - `prices` says what each tile of the land costs, at least 1. The first tile of a way is free.
/// - `extra` adds to the price of a tile, or rules it out by returning None. It is never below 0.
///
/// Of ways that cost the same, the one wins whose last tile comes first by X and then Y. The same
/// goes for the tile before each tile.
#[expect(
    clippy::indexing_slicing,
    reason = "The tile before another one is done first, so `came_from` has it"
)]
pub fn cheapest_way<Extra>(
    prices: &BTreeMap<Square, i32>,
    starts: &[Square],
    ends: &BTreeSet<Square>,
    extra: Extra,
) -> Vec<Square>
where
    Extra: Fn(Square) -> Option<i32>,
{
    // This is Dijkstra's algorithm: always go on from the cheapest tile found so far. Since no tile
    // has a price below 0, nothing found later can lead to that tile for less.
    // https://en.wikipedia.org/wiki/Dijkstra%27s_algorithm
    //
    // - `queue` has tiles to look at, each with the price of the whole way to it and the tile
    //   before it. `BinaryHeap` gives the largest first, and `Reverse` turns that around.
    // - `came_from` has every tile that is done, with the tile before it. A start has none.
    //
    // A tile gets into the queue once for each neighbor that leads to it. A heap cannot change what
    // is in it, so all of them stay, and only the first to come out counts.
    //
    // The heap compares price, tile and tile before, in this order. That decides between ways that
    // cost the same, and the sim engine in Python compares the same three.
    let mut came_from: BTreeMap<Square, Option<Square>> = BTreeMap::new();
    let mut queue: BinaryHeap<_> = starts
        .iter()
        .filter(|&&tile| extra(tile).is_some())
        .map(|&tile| Reverse((0, tile, None)))
        .collect();
    while let Some(Reverse((total, tile, before))) = queue.pop() {
        if came_from.contains_key(&tile) {
            continue;
        }
        came_from.insert(tile, before);
        if ends.contains(&tile) {
            // Follow `came_from` from the end back to a start.
            return successors(Some(tile), |step| came_from[step]).collect();
        }
        for (dx, dy) in DIRECTIONS {
            let beside = (tile.0 + dx, tile.1 + dy);
            if let Some(price) = prices.get(&beside)
                && !came_from.contains_key(&beside)
                && let Some(more) = extra(beside)
            {
                queue.push(Reverse((total + price + more, beside, Some(tile))));
            }
        }
    }
    Vec::new()
}
