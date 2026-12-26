//! Line of sight: what a unit on one tile can see. The rules are in `docs/rules.md#sight`.
//!
//! Every line is followed from tile to tile, and nothing is remembered. A grenade can fly in an arc,
//! which passes through the same tiles as a straight line and differs only in its heights.
//!
//! This is the simple way, and in Rust it is fast enough. Python needs a cleverer one, which the top
//! of `src/xpired/sight.py` explains. `docs/adr/0005-sight-with-real-heights.md#why` says why we do not
//! use shadowcasting, which many games have.

use std::cmp::Ordering;
use std::collections::BTreeSet;
use std::iter::once_with;

use crate::battle::terrain_grid::{Side, Spot, TerrainGrid};
use crate::map_data::{DIRECTIONS, Edge, Position};

// How a line is followed
//
// A line goes from the middle of one tile to the middle of another. `Route` lists the tiles on the
// way and where the line leaves each of them. `is_clear` asks at every tile whether something is in
// the way at the height that the line has there.
//
// That calls for fractions, and rules use whole numbers only, so that every computer gets the same
// result. So we pick units in which everything that matters comes out whole. Think of somebody who
// walks along the line at a steady speed. The whole walk takes `length`, which is twice the number
// of columns times the number of rows, each counted as at least 1. To a tile 3 to the east and 2 to
// the south, it is 12:
//
// - It gets to the next column every 4 units of time, and the first time after half of that,
//   because it starts in the middle of a tile: at 2, 6 and 10.
// - It gets to the next row every 6 units, and the first time after 3: at 3 and 9.
// - So it goes east at 2, south at 3, east at 6, south at 9 and east at 10, and arrives at 12.
//
// When both come at the same time, the line goes exactly through a corner. With 3 to the east and 1
// to the south, that happens at 3, which is half of 6.
//
// Heights work in the same way. If the eyes are at 6 and at 14, then after 3 of 12 units the line
// is at 6 + 8 * 3 / 12 = 8. `Heights` keeps everything multiplied by `length`, and divides only at
// the end. After 2 units that gives 7 and a third. All surfaces are at whole heights, so `Height`
// keeps only what we need to compare it with them: 7, and a little more.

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
    // Whoever asks, the lines between two tiles come in the same order. So they are always worked
    // out from the first tile by position.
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
    // The last step ends in the middle of a tile, so it crosses no edge.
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
        // Each set has the glass on one open way. An empty one is a way around the glass.
        if open_ways.iter().all(|panes| !panes.is_empty()) {
            let broken: BTreeSet<u32> = open_ways.into_iter().flatten().collect();
            found.extend(broken);
        }
    }
    // Glass that stands on tiles has edges on several sides, so the way can cross the same one
    // twice. It breaks the first time. `insert` says whether the ID is new.
    let mut known = BTreeSet::new();
    found.retain(|&pane| known.insert(pane));
    found
}

/// List the tiles that a clear line passes over on its way, without the two at its ends.
///
/// The line passes through one tile of the map after the other, and there can be floors above each
/// other. So of those, it is the highest one whose surface is not above the line where the line
/// leaves the tile. Where there is none, such as at a hole in the ground, that tile is left out.
#[must_use]
pub fn tiles_below(grid: &TerrainGrid, start: Position, end: Position) -> Vec<Position> {
    let (Some(from), Some(to)) = (grid.spot(start), grid.spot(end)) else {
        return Vec::new();
    };
    let route = Route::between(start, end);
    let heights = Heights::new(grid, from, to, Flight::Line, route.length);
    route
        .skip(1)
        .filter(|step| step.out != (0, 0))
        .filter_map(|step| {
            let height = heights.at(step.time);
            let mut floors = grid.column(step.x, step.y).iter().rev();
            floors.find(|spot| height.is_from(spot.toward(step.out)))
        })
        .map(Spot::position)
        .collect()
}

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

/// Find the clear lines between two units, in the order that the rules give them.
///
/// `leaning` has the tiles that the first unit can lean into, which [`leans`] returns. The caller
/// passes it in because [`visible_from`] needs the same list for every tile around a unit.
///
/// Every line is followed only when the caller asks for it, and `once_with` does that for a single
/// one. Whoever wants to know only whether there is any can stop at the first.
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

/// List the tiles that a unit can lean into to look around something high beside it. The rules are
/// in `docs/rules.md#leaning`.
///
/// The order decides which of several equally good lines a shot takes, so it is part of the rules.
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
        // These are the two ways along the obstacle. If it is in the north, which is (0, -1), they
        // are (-1, 0) and (1, 0): west, then east.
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

/// Follow a line or an arc from tile to tile, and say whether it gets to the end.
///
/// Two things can stop it: a floor inside a tile (`pass_floors`), and the ground or an obstacle on
/// an edge between two tiles (`gets_out`). `here` is the point where it entered the current tile.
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
        // An arc can turn from going up to going down above the middle of a tile. Then it passes
        // through this tile in two parts: up to the turn, and from there to the edge.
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

/// How a line passes through one tile.
///
/// `out` is where it leaves, as the way there from the middle of the tile: (1, 0) is the east side,
/// and (1, -1) the northeast corner. It is (0, 0) for the last tile, where the line ends in the
/// middle. `time` is when that happens.
struct Step {
    x: i32,
    y: i32,
    out: (i32, i32),
    time: i64,
}

/// The tiles on a straight line, from its first to its last one. The top of this file explains the
/// units of time, with an example.
///
/// `per_column` and `per_row` are how long it takes from one column or row to the next, and
/// `next_column` and `next_row` when it gets to the next one.
struct Route {
    x: i32,
    y: i32,
    way: (i32, i32),
    length: i64,
    per_column: i64,
    per_row: i64,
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
            // A line straight north or south never gets to another column. `length` is when the
            // line ends, so `next` never takes this for a new column. The same goes for rows.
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
        reason = "The compiler does it by itself on Arm, and nobody has checked amd64"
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

/// How high a line is at some point: `whole`, rounded down, and whether it is more than that.
///
/// One division gives this for a point. Then it can be compared with every surface there without
/// multiplying each of them by `length`.
#[derive(Clone, Copy)]
struct Height {
    whole: i64,
    is_more: bool,
}

impl Height {
    fn is_from(self, surface: i32) -> bool {
        self.whole >= i64::from(surface)
    }

    fn cmp(self, surface: i32) -> Ordering {
        let more = self.is_more.cmp(&false);
        self.whole.cmp(&i64::from(surface)).then(more)
    }
}

/// How high a line or an arc is at any time. The top of this file has an example.
///
/// `start`, `climb` and `descent` are multiplied by `length`. `climb` is what the line gains in
/// each unit of time. An arc has that only until `turn`, which is half of the way, and `descent`
/// from there on. `length` is always even, so half of it is a whole number too.
struct Heights {
    length: i64,
    start: i64,
    climb: i64,
    descent: i64,
    turn: Option<i64>,
}

impl Heights {
    fn new(grid: &TerrainGrid, start: &Spot, end: &Spot, flight: Flight, length: i64) -> Self {
        let rules = grid.rules();
        let [from, to] = [start, end].map(|spot| i64::from(spot.middle() + rules.eye_height));
        let top = i64::from(start.middle().max(end.middle()) + rules.throw_height);
        let (climb, descent, turn) = match flight {
            Flight::Line => (to - from, 0, None),
            // Each part has only half of the time, so its height changes twice as much in each
            // unit.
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
            // Heights in a ditch can be below 0. `/` rounds toward 0, so -1 / 12 is 0, and the line
            // would count as being at 0. `div_euclid` rounds down, to -1.
            whole: height.div_euclid(self.length),
            is_more: height.rem_euclid(self.length) > 0,
        }
    }
}

/// Where a line enters a tile: `side` is the way there from the middle of the tile, as in [`Step`].
/// It is (0, 0) in the middle itself, where a line starts and where an arc can turn.
struct Point {
    side: (i32, i32),
    height: Height,
    slips: Slips,
}

/// Whether a line left the last tile exactly at the height of a floor there, and from which side it
/// came.
///
/// Take a floor at height 8 that covers two tiles. A line comes down from 10, is at exactly 8 where
/// the two tiles meet, and goes on down to 6. In the first tile it is never below the floor, and in
/// the second one never above it. Each tile by itself would let it pass, and it would slip through
/// between them. So the first tile notes `from_above`, and the second one stops the line. The
/// ground counts here too.
#[derive(Clone, Copy, Default)]
struct Slips {
    from_above: bool,
    from_below: bool,
}

/// Follow a line through one tile, past the floors of all levels, or return None if one blocks it.
///
/// It goes from the point `from` to the side or corner `out`, where it is at `height`. For every
/// floor, this compares the line with it at both ends. The answer is what the next tile has to
/// know, as [`Slips`] explains.
//
// What `inline(always)` does: while the compiler makes machine code, it copies the body of this
// function into the places that call it. Then nothing is spent on the call, and the compiler can
// simplify both together. Usually it decides by itself where that is worth it.
//
// Why here: `is_clear` runs for every line of sight, and this once or twice for every tile on the
// line. Most of the time of a replay goes into following lines. Measured on Arm, the compiler does
// not copy this function by itself, and we do not know why. Without the attribute, a replay takes
// about a tenth longer.
//
// Why only here: on the other small functions of this loop it brought nothing more, and every copy
// makes the program larger. Read `docs/speed.md#dry-holes`, and measure, before you put it
// anywhere else.
#[expect(
    clippy::inline_always,
    reason = "A replay takes about a tenth longer without it, as the comment above explains"
)]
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
            // It goes in on one side of the floor and out on the other. The ground does not count
            // here, because it blocks only at the edges of a tile, which `blocks` looks at.
            (Ordering::Less, Ordering::Greater) | (Ordering::Greater, Ordering::Less)
                if spot.position().level > 0 =>
            {
                return None;
            }
            // It would slip through between two tiles, as `Slips` explains.
            (Ordering::Equal, Ordering::Less) if slips.from_above => return None,
            (Ordering::Equal, Ordering::Greater) if slips.from_below => return None,
            (Ordering::Greater, Ordering::Equal) => leaving.from_above = true,
            (Ordering::Less, Ordering::Equal) => leaving.from_below = true,
            _ => {}
        }
    }
    Some(leaving)
}

/// Say whether a line gets out of a tile, over the edge or around the corner where it leaves.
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

/// List the two ways around the corner that a line goes through, each with the two edges it
/// crosses.
///
/// To the southeast, one way is east and then south, and the other one south and then east. The
/// line gets past if one of them is open. A line through a side crosses a single edge, and then all
/// four are that one.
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

/// Name a place on the map. The level means nothing here, because `TerrainGrid::sides` returns what
/// is on an edge on every level.
const fn ground_at(x: i32, y: i32) -> Position {
    Position { x, y, level: 0 }
}

/// Say whether the ground or an obstacle on an edge is in the way at a height.
///
/// Everything below the surface of the ground is solid. A floor on a higher level is thin, so a
/// line below it gets past.
fn blocks(grid: &TerrainGrid, edge: Edge, height: Height) -> bool {
    grid.sides(edge).iter().any(|side| {
        let top = side.surface + side.barrier.map_or(0, |barrier| barrier.height);
        !height.is_from(top) && (side.level == 0 || height.is_from(side.surface))
    })
}
