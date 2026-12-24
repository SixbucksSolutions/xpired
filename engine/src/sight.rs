//! Line of sight: what a unit on one tile can see. The rules are in `docs/rules.md`.
//!
//! Every line is followed from tile to tile, and nothing is remembered. A grenade can fly in an arc,
//! which passes through the same tiles as a straight line and differs only in its heights.

use std::cmp::Ordering;
use std::collections::BTreeSet;
use std::iter::once_with;

use crate::battle::terrain_grid::{Side, Spot, TerrainGrid};
use crate::map_data::{DIRECTIONS, Edge, Position};

/// Return the ends of every clear line between units on two tiles, in a fixed order.
///
/// Each pair has the end at `a` and then the one at `b`. An end is a tile beside its unit when that
/// unit leans out, and only one of the two ever does. The list is empty when there is no clear
/// line, or no tile at one of the two positions. How far they are apart does not matter.
///
/// The line without leaning comes first. The two ends of a ladder or stairs always have it,
/// whatever is in the way. Then come those where the unit whose position comes first leans, then
/// the others. A unit looks for high cover to its north, east, south and west, and leans to its
/// right before its left when it faces the cover to the east or west, and to its left first
/// otherwise.
#[must_use]
#[expect(
    clippy::module_name_repetitions,
    reason = "The sim engine in Python calls it that too"
)]
pub fn sight_lines(grid: &TerrainGrid, a: Position, b: Position) -> Vec<(Position, Position)> {
    if b < a {
        let lines = sight_lines(grid, b, a);
        return lines.into_iter().map(|(from, to)| (to, from)).collect();
    }
    let (Some(start), Some(end)) = (grid.spot(a), grid.spot(b)) else {
        return Vec::new();
    };
    find_lines(grid, start, &leans(grid, start), end).collect()
}

/// Say whether units on two tiles could see each other, however far they are apart.
///
/// One of them may have to lean out for that. The answer is no when there is no tile at one of the
/// two positions.
#[must_use]
pub fn can_see(grid: &TerrainGrid, a: Position, b: Position) -> bool {
    if let (Some(start), Some(end)) = (grid.spot(a), grid.spot(b)) {
        let leaning = leans(grid, start);
        find_lines(grid, start, &leaning, end).next().is_some()
    } else {
        false
    }
}

/// How something gets from the eyes above one tile to those above another.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Flight {
    /// Straight there.
    Line,
    /// Straight to a point above the middle of the way, and straight down from there. That point
    /// is `throw_height` from the rules above the higher of the two tiles.
    Arc,
}

/// Say whether nothing is in the way between the eyes above two tiles.
///
/// Nobody leans here, and a ladder between the two does not help. The answer is no when there is no
/// tile at one of the two positions.
#[must_use]
pub fn is_open(grid: &TerrainGrid, a: Position, b: Position, flight: Flight) -> bool {
    match (grid.spot(a), grid.spot(b)) {
        (Some(start), Some(end)) => is_clear(grid, start, end, flight),
        _ => false,
    }
}

/// List the IDs of the glass walls that a shot or a grenade breaks on a clear way, in the order it
/// gets there. Whether the way is clear is not checked here.
///
/// At a corner, it takes a way around that is open and has no glass wall on it. If there is none,
/// every glass wall on the open ways breaks. Those it gets to at the same time are in the order of
/// their IDs.
#[must_use]
pub fn shattered_by(
    grid: &TerrainGrid,
    start: Position,
    end: Position,
    flight: Flight,
) -> Vec<u32> {
    let (Some(from), Some(to)) = (grid.spot(start), grid.spot(end)) else {
        return Vec::new();
    };
    let route = Route::between(start, end);
    let heights = Heights::new(grid, from, to, flight, route.length);
    let mut found = Vec::new();
    // The last step ends in the middle of a tile, so it crosses nothing.
    for step in route.filter(|step| step.out != (0, 0)) {
        let height = heights.at(step.time);
        let open_ways: Vec<BTreeSet<u32>> = ways_out(step.x, step.y, step.out)
            .iter()
            .filter(|way| {
                let mut edges = way.iter();
                edges.all(|&edge| !blocks(grid, edge, height))
            })
            .map(|way| {
                let panes = way.iter().flat_map(|&edge| panes_on(grid, edge, height));
                panes.collect()
            })
            .collect();
        if open_ways.iter().all(|panes| !panes.is_empty()) {
            let broken: BTreeSet<u32> = open_ways.into_iter().flatten().collect();
            found.extend(broken);
        }
    }
    // A long pane can be in the way twice, and breaks the first time.
    let mut known = BTreeSet::new();
    found.retain(|&pane| known.insert(pane));
    found
}

/// List the glass walls on all levels of an edge that something at this height goes through.
fn panes_on(grid: &TerrainGrid, edge: Edge, height: Height) -> Vec<u32> {
    let glass_height = grid.rules().glass_height;
    let is_hit = |side: &&Side| {
        let top = side.surface + glass_height;
        side.barrier.is_some() && height.is_from(side.surface) && !height.is_from(top)
    };
    grid.sides(edge)
        .iter()
        .filter(is_hit)
        .flat_map(|side| {
            grid.standing_on(Edge {
                level: side.level,
                ..edge
            })
        })
        .filter(|obstacle| obstacle.glass && obstacle.height == 0)
        .map(|obstacle| obstacle.id)
        .collect()
}

/// List every tile a unit can see within a distance in tiles, in the order of their positions.
///
/// A tile counts when somebody on it could be seen, even by leaning out from there. The unit's own
/// tile is in the list, and so are tiles that nobody can stand on.
#[must_use]
pub fn visible_from(grid: &TerrainGrid, tile: Position, radius: u32) -> Vec<Position> {
    let Some(here) = grid.spot(tile) else {
        return Vec::new();
    };
    let leaning = leans(grid, here);
    grid.spots_near(tile, u64::from(radius).pow(2))
        .filter(|there| find_lines(grid, here, &leaning, there).next().is_some())
        .map(Spot::position)
        .collect()
}

/// Find the clear lines between two units one by one, when it is known where the first can lean.
fn find_lines(
    grid: &TerrainGrid,
    start: &Spot,
    leaning: &[&Spot],
    end: &Spot,
) -> impl Iterator<Item = (Position, Position)> {
    let (a, b) = (start.position(), end.position());
    let is_linked = start
        .links()
        .iter()
        .any(|&(target, _)| grid.numbered(target).position() == b);
    let direct = once_with(move || is_linked || is_clear(grid, start, end, Flight::Line))
        .filter_map(move |is_open| is_open.then_some((a, b)));
    let from_beside = leaning
        .iter()
        .filter(move |point| is_clear(grid, point, end, Flight::Line))
        .map(move |point| (point.position(), b));
    let to_beside = once_with(move || leans(grid, end))
        .flatten()
        .filter(move |point| is_clear(grid, start, point, Flight::Line))
        .map(move |point| (a, point.position()));
    direct.chain(from_beside).chain(to_beside)
}

/// List the tiles that a unit can lean into around high cover.
fn leans<'grid>(grid: &'grid TerrainGrid, spot: &Spot) -> Vec<&'grid Spot> {
    let (at, rules) = (spot.position(), grid.rules());
    let mut points: Vec<&Spot> = Vec::new();
    for (dx, dy) in DIRECTIONS {
        let barrier = grid
            .side(Edge::beside(at, dx, dy))
            .and_then(|side| side.barrier);
        if barrier.is_none_or(|barrier| barrier.height < rules.lean_height) {
            continue;
        }
        for (aside_x, aside_y) in [(dy, dx), (-dy, -dx)] {
            let side = grid.side(Edge::beside(at, aside_x, aside_y));
            let is_open =
                side.is_some_and(|side| side.barrier.is_none() && side.step <= rules.easy_step);
            let beside = at.beside(aside_x, aside_y);
            if let Some(point) = grid.spot(beside)
                && is_open
                && point.is_standable()
                && points.iter().all(|known| known.position() != beside)
            {
                points.push(point);
            }
        }
    }
    points
}

/// Say whether nothing is between the eyes of units in the middle of two tiles.
fn is_clear(grid: &TerrainGrid, start: &Spot, end: &Spot, flight: Flight) -> bool {
    let route = Route::between(start.position(), end.position());
    let heights = Heights::new(grid, start, end, flight, route.length);
    let mut here = Point {
        side: (0, 0),
        height: heights.at(0),
        slips: Slips::default(),
    };
    let mut before = 0;
    for step in route {
        // An arc may turn above the middle of a tile. That is the end of one line and the start of
        // another, without an edge between them.
        if let Some(turn) = heights
            .turn
            .filter(|&turn| before < turn && turn < step.time)
        {
            let top = heights.at(turn);
            let Some(slips) = pass_floors(grid, &step, &here, ((0, 0), top)) else {
                return false;
            };
            here = Point {
                side: (0, 0),
                height: top,
                slips,
            };
        }
        let height = heights.at(step.time);
        if step.out != (0, 0) && !gets_out(grid, &step, height) {
            return false;
        }
        let Some(slips) = pass_floors(grid, &step, &here, (step.out, height)) else {
            return false;
        };
        here = Point {
            side: (-step.out.0, -step.out.1),
            height,
            slips,
        };
        before = step.time;
    }
    true
}

/// How a line passes through one tile. It leaves at some time through a side or a corner, which is
/// named by the way to it from the middle. The last step ends in the middle instead.
struct Step {
    x: i32,
    y: i32,
    out: (i32, i32),
    time: i64,
}

/// The tiles on a straight line, from the one where it starts to the one where it ends.
///
/// The line takes `length` to get there, which makes the time at every edge a whole number, and
/// also half of the whole time.
struct Route {
    x: i32,
    y: i32,
    way: (i32, i32),
    length: i64,
    /// How long the line takes from one column of tiles to the next, and from one row to the next.
    per_column: i64,
    per_row: i64,
    /// When it gets to the next column and to the next row.
    next_column: i64,
    next_row: i64,
    is_done: bool,
}

impl Route {
    fn between(from: Position, to: Position) -> Self {
        let (dx, dy) = (to.x - from.x, to.y - from.y);
        let (across, down) = (i64::from(dx.abs()).max(1), i64::from(dy.abs()).max(1));
        let length = 2 * across * down;
        Self {
            x: from.x,
            y: from.y,
            way: (dx.signum(), dy.signum()),
            length,
            per_column: 2 * down,
            per_row: 2 * across,
            next_column: if dx == 0 { length } else { down },
            next_row: if dy == 0 { length } else { across },
            is_done: false,
        }
    }
}

impl Iterator for Route {
    type Item = Step;

    #[expect(
        clippy::inline_always,
        reason = "Most of the time goes here, and overflow checks make it look too long to the compiler"
    )]
    #[inline(always)]
    fn next(&mut self) -> Option<Step> {
        if self.is_done {
            return None;
        }
        let time = self.next_column.min(self.next_row).min(self.length);
        let mut out = (0, 0);
        if time < self.length {
            if time == self.next_column {
                out.0 = self.way.0;
                self.next_column += self.per_column;
            }
            if time == self.next_row {
                out.1 = self.way.1;
                self.next_row += self.per_row;
            }
        } else {
            self.is_done = true;
        }
        let step = Step {
            x: self.x,
            y: self.y,
            out,
            time,
        };
        self.x += out.0;
        self.y += out.1;
        Some(step)
    }
}

/// How high something is: a whole number, and whether it is a little more than that.
///
/// All surfaces are at whole numbers, so nothing has to know how much more it is.
#[derive(Clone, Copy)]
struct Height {
    whole: i64,
    is_more: bool,
}

impl Height {
    /// Say whether this is at a surface or above it.
    fn is_from(self, surface: i32) -> bool {
        self.whole >= i64::from(surface)
    }

    fn cmp(self, surface: i32) -> Ordering {
        let more = self.is_more.cmp(&false);
        self.whole.cmp(&i64::from(surface)).then(more)
    }
}

/// How high something is on its way. Inside, all heights are multiplied by `length`, so that they
/// are whole numbers.
struct Heights {
    length: i64,
    start: i64,
    /// How much it climbs in each unit of time, before and after its turn.
    climb: i64,
    descent: i64,
    /// When an arc turns, which is after half of its time.
    turn: Option<i64>,
}

impl Heights {
    fn new(grid: &TerrainGrid, start: &Spot, end: &Spot, flight: Flight, length: i64) -> Self {
        let rules = grid.rules();
        let [from, to] = [start, end].map(|spot| i64::from(spot.middle() + rules.eye_height));
        let top = i64::from(start.middle().max(end.middle()) + rules.throw_height);
        let (climb, descent, turn) = match flight {
            Flight::Line => (to - from, 0, None),
            Flight::Arc => (2 * (top - from), 2 * (to - top), Some(length / 2)),
        };
        Self {
            length,
            start: from * length,
            climb,
            descent,
            turn,
        }
    }

    fn at(&self, time: i64) -> Height {
        let height = match self.turn {
            Some(turn) if time > turn => {
                self.start + self.climb * turn + self.descent * (time - turn)
            }
            _ => self.start + self.climb * time,
        };
        Height {
            whole: height.div_euclid(self.length),
            is_more: height.rem_euclid(self.length) > 0,
        }
    }
}

/// Where a line enters a tile: a side or a corner, named by the way to it from the middle, or the
/// middle itself.
struct Point {
    side: (i32, i32),
    height: Height,
    slips: Slips,
}

/// Whether a line left the last tile exactly at the end of a surface, after it was above or below.
#[derive(Clone, Copy, Default)]
struct Slips {
    from_above: bool,
    from_below: bool,
}

/// Follow a line through the surfaces of one tile, or return None if one of them blocks it.
///
/// It goes from one point to another, which is given by the way to it and its height.
#[expect(clippy::inline_always, reason = "The same as for `Route::next`")]
#[inline(always)]
fn pass_floors(
    grid: &TerrainGrid,
    step: &Step,
    from: &Point,
    (out, height): ((i32, i32), Height),
) -> Option<Slips> {
    let slips = from.slips;
    let mut leaving = Slips::default();
    for spot in grid.column(step.x, step.y) {
        let before = from.height.cmp(spot.toward(from.side));
        let after = height.cmp(spot.toward(out));
        match (before, after) {
            // The ground has no underside, so its edges are what blocks a line.
            (Ordering::Less, Ordering::Greater) | (Ordering::Greater, Ordering::Less)
                if spot.position().level > 0 =>
            {
                return None;
            }
            // Two surfaces meet exactly here, and the line goes through between them.
            (Ordering::Equal, Ordering::Less) if slips.from_above => return None,
            (Ordering::Equal, Ordering::Greater) if slips.from_below => return None,
            (Ordering::Greater, Ordering::Equal) => leaving.from_above = true,
            (Ordering::Less, Ordering::Equal) => leaving.from_below = true,
            _ => {}
        }
    }
    Some(leaving)
}

/// Say whether a line gets out of a tile. At a corner, one of the two ways around is enough.
#[expect(clippy::inline_always, reason = "The same as for `Route::next`")]
#[inline(always)]
fn gets_out(grid: &TerrainGrid, step: &Step, height: Height) -> bool {
    let is_open = |edge| !blocks(grid, edge, height);
    let (dx, dy) = step.out;
    if dx == 0 || dy == 0 {
        return is_open(Edge::beside(ground_at(step.x, step.y), dx, dy));
    }
    ways_out(step.x, step.y, step.out)
        .into_iter()
        .any(|way| way.into_iter().all(is_open))
}

/// Return the two ways out of a tile, each with the two edges it crosses.
///
/// Only a corner has two different ones. Otherwise all four edges are the same.
const fn ways_out(x: i32, y: i32, (dx, dy): (i32, i32)) -> [[Edge; 2]; 2] {
    let tile = ground_at(x, y);
    if dx == 0 || dy == 0 {
        return [[Edge::beside(tile, dx, dy); 2]; 2];
    }
    [
        [
            Edge::beside(tile, dx, 0),
            Edge::beside(tile.beside(dx, 0), 0, dy),
        ],
        [
            Edge::beside(tile, 0, dy),
            Edge::beside(tile.beside(0, dy), dx, 0),
        ],
    ]
}

const fn ground_at(x: i32, y: i32) -> Position {
    Position { x, y, level: 0 }
}

/// Say whether the ground or an obstacle on any level of an edge blocks a line at a height.
fn blocks(grid: &TerrainGrid, edge: Edge, height: Height) -> bool {
    grid.sides(edge).iter().any(|side| {
        let top = side.surface + side.barrier.map_or(0, |barrier| barrier.height);
        !height.is_from(top) && (side.level == 0 || height.is_from(side.surface))
    })
}
