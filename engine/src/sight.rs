//! Line of sight: what a unit on one tile can see. The rules are in ADR0005.
//!
//! Every line is followed from tile to tile, and nothing is remembered.

use std::cmp::Ordering;
use std::iter::once_with;

use crate::grid::{Grid, Spot};
use crate::map_data::{DIRECTIONS, Edge, Position};

/// Return the ends of every clear line between units on two tiles, in a fixed order.
///
/// One of the ends is a tile beside its unit when that unit has to lean. The line without leaning
/// comes first, then those where the unit whose position comes first leans, then the others. A unit
/// looks for high cover to its north, east, south and west, and leans to its right before its left
/// when it faces the cover to the east or west, and to its left first otherwise.
#[must_use]
#[expect(
    clippy::module_name_repetitions,
    reason = "The Python engine calls it that too"
)]
pub fn sight_lines(grid: &Grid, a: Position, b: Position) -> Vec<(Position, Position)> {
    if b < a {
        let lines = sight_lines(grid, b, a);
        return lines.into_iter().map(|(from, to)| (to, from)).collect();
    }
    let (Some(start), Some(end)) = (grid.spot(a), grid.spot(b)) else {
        return Vec::new();
    };
    find_lines(grid, start, &leans(grid, start), end).collect()
}

/// List every tile a unit can see within a distance, in the order of their positions.
#[must_use]
pub fn visible_from(grid: &Grid, tile: Position, radius: u32) -> Vec<Position> {
    let Some(here) = grid.spot(tile) else {
        return Vec::new();
    };
    let leaning = leans(grid, here);
    let nearby = |center: i32, end: i32| {
        let last = center.saturating_add_unsigned(radius).min(end - 1);
        center.saturating_sub_unsigned(radius).max(0)..=last
    };
    let squared = |distance: u32| u64::from(distance).pow(2);
    let (width, height) = grid.size();
    let mut seen = Vec::new();
    for x in nearby(tile.x, width) {
        for y in nearby(tile.y, height) {
            let away = squared(x.abs_diff(tile.x)) + squared(y.abs_diff(tile.y));
            if away <= squared(radius) {
                let visible =
                    |there: &&Spot| find_lines(grid, here, &leaning, there).next().is_some();
                let column = grid.column(x, y).iter().filter(visible);
                seen.extend(column.map(Spot::position));
            }
        }
    }
    seen
}

/// Find the clear lines between two units one by one, when it is known where the first can lean.
fn find_lines(
    grid: &Grid,
    start: &Spot,
    leaning: &[&Spot],
    end: &Spot,
) -> impl Iterator<Item = (Position, Position)> {
    let (a, b) = (start.position(), end.position());
    let is_linked = start
        .links()
        .iter()
        .any(|&(target, _)| grid.numbered(target).position() == b);
    let direct = once_with(move || is_linked || is_clear(grid, start, end))
        .filter_map(move |is_open| is_open.then_some((a, b)));
    let from_beside = leaning
        .iter()
        .filter(move |point| is_clear(grid, point, end))
        .map(move |point| (point.position(), b));
    let to_beside = once_with(move || leans(grid, end))
        .flatten()
        .filter(move |point| is_clear(grid, start, point))
        .map(move |point| (a, point.position()));
    direct.chain(from_beside).chain(to_beside)
}

/// List the tiles that a unit can lean into around high cover.
fn leans<'grid>(grid: &'grid Grid, spot: &Spot) -> Vec<&'grid Spot> {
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
///
/// The line takes `length` to get there, which makes the time at every edge a whole number. All
/// heights here are multiplied by `length` for the same reason.
fn is_clear(grid: &Grid, start: &Spot, end: &Spot) -> bool {
    let (from, to) = (start.position(), end.position());
    let (dx, dy) = (to.x - from.x, to.y - from.y);
    let (across, down) = (i64::from(dx.abs()).max(1), i64::from(dy.abs()).max(1));
    let length = 2 * across * down;
    let eyes = i64::from(start.middle() + grid.rules().eye_height) * length;
    let rise = i64::from(end.middle() - start.middle());

    // When the line gets to the next column of tiles, and to the next row.
    let mut next_column = if dx == 0 { length } else { down };
    let mut next_row = if dy == 0 { length } else { across };
    let mut here = Point {
        x: from.x,
        y: from.y,
        side: (0, 0),
        height: eyes,
    };
    let mut slips = Slips::default();
    loop {
        let time = next_column.min(next_row).min(length);
        let height = eyes + rise * time;
        let mut out = (0, 0);
        if time < length {
            if time == next_column {
                out.0 = dx.signum();
                next_column += 2 * down;
            }
            if time == next_row {
                out.1 = dy.signum();
                next_row += 2 * across;
            }
        }
        let Some(leaving) = pass_floors(grid, &here, out, height, length, slips) else {
            return false;
        };
        if time == length {
            return true;
        }
        if !gets_out(grid, &here, out, height, length) {
            return false;
        }
        slips = leaving;
        here = Point {
            x: here.x + out.0,
            y: here.y + out.1,
            side: (-out.0, -out.1),
            height,
        };
    }
}

/// Where a line enters a tile: a side or a corner, named by the way to it from the middle.
struct Point {
    x: i32,
    y: i32,
    side: (i32, i32),
    height: i64,
}

/// Whether a line left the last tile exactly at the end of a surface, after it was above or below.
#[derive(Clone, Copy, Default)]
struct Slips {
    from_above: bool,
    from_below: bool,
}

/// Follow a line through the surfaces of one tile, or return None if one of them blocks it.
fn pass_floors(
    grid: &Grid,
    here: &Point,
    out: (i32, i32),
    height: i64,
    length: i64,
    slips: Slips,
) -> Option<Slips> {
    let mut leaving = Slips::default();
    for spot in grid.column(here.x, here.y) {
        let before = here
            .height
            .cmp(&(i64::from(spot.toward(here.side)) * length));
        let after = height.cmp(&(i64::from(spot.toward(out)) * length));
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
fn gets_out(grid: &Grid, here: &Point, (dx, dy): (i32, i32), height: i64, length: i64) -> bool {
    let at = |x, y| Position { x, y, level: 0 };
    let tile = at(here.x, here.y);
    let is_open = |from, x, y| !blocks(grid, Edge::beside(from, x, y), height, length);
    if dx == 0 || dy == 0 {
        return is_open(tile, dx, dy);
    }
    (is_open(tile, dx, 0) && is_open(tile.beside(dx, 0), 0, dy))
        || (is_open(tile, 0, dy) && is_open(tile.beside(0, dy), dx, 0))
}

/// Say whether the ground or an obstacle on any level of an edge blocks a line at a height.
fn blocks(grid: &Grid, edge: Edge, height: i64, length: i64) -> bool {
    grid.sides(edge).iter().any(|side| {
        let bottom = i64::from(side.surface) * length;
        let top = bottom + side.barrier.map_or(0, |barrier| i64::from(barrier.height)) * length;
        (side.level == 0 || bottom <= height) && height < top
    })
}
