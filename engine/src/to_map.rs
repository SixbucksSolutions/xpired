//! From drawings to a map.
//!
//! `src/xpired/drawing.py` explains how to draw one. Everything here is listed in a fixed order,
//! because obstacles and links are known by their numbers.

use std::collections::BTreeSet;

use crate::data::{Game, GeneratorError, Kind, Storey};
use crate::drawing::{Drawing, NOTHING, Square, direction_of, is_odd};
use crate::map_data::{
    DIRECTIONS, EXPLOSIONS, Edge, HIGH, LOW, Link, MapData, NORTH_EDGE, ObstacleData, Position,
    STOREY, Structure, Tile, WEST_EDGE,
};

/// Ground that a stair is made of.
pub const STAIRS: char = '/';
/// A flat roof, which people can stand on.
pub const ROOF: char = '^';
/// In a drawing of what is above a floor, a hole, such as the one above some stairs. What is below
/// it still counts as indoors.
pub const HOLE: char = 'O';

/// In a relief, level ground. A digit from 1 to 9 is that much higher.
pub const LEVEL: char = '+';
/// In a relief, a ditch. It is [`LOW`] below level ground.
pub const DITCH: char = '-';

/// The foot of a ladder.
pub const LADDER: char = 'L';
/// On the edge between two tiles, this means that the thing on one continues on the other.
pub const JOINT: char = '.';

/// In movement points for each storey, up or down. A step on the ground costs 2.
const LADDER_COST: i32 = 4;
/// In movement points, for the step from the upper stair to the next floor.
const STAIRS_COST: u32 = 2;

/// A building with fewer supports, such as a tea house with paper walls, never collapses.
const FEWEST_SUPPORTS: usize = 4;

/// A building, in drawings as large as the whole map.
#[derive(Clone, Debug)]
pub struct Building {
    pub name: String,
    /// What is above its ground floor.
    pub roof: Drawing,
    pub upper: Vec<Storey>,
}

/// Everything about a map, in drawings.
#[derive(Clone, Debug)]
pub struct Plan {
    pub name: String,
    pub ground: Drawing,
    pub relief: Drawing,
    /// What stands on the ground, with edges.
    pub marks: Drawing,
    pub buildings: Vec<Building>,
}

/// Where an obstacle stands: on one or more tiles, or on the edge between two.
enum Stand {
    On(Vec<Position>),
    Between(Edge),
}

/// Turn drawings into a map.
///
/// Obstacles are numbered from 1: first those on the ground, then those on the upper floors of each
/// building, and at the end the low walls around the roofs. Each drawing is read row by row.
/// Ladders come before stairs. The tiles go by level, and then row by row.
///
/// # Errors
///
/// Returns what is wrong with the drawings, such as a slope or stairs that lead nowhere.
pub fn to_map(data: &Game, plan: &Plan) -> Result<MapData, GeneratorError> {
    let Plan {
        name,
        ground,
        relief,
        marks,
        buildings,
    } = plan;
    let mut above = Vec::new();
    for building in buildings {
        above.extend(tiles_above(building)?);
    }
    let mut tiles = ground_tiles(ground, relief)?;
    tiles.extend(&above);
    let stairs = lead_stairs_up(data, &tiles)?;

    // Every drawing with obstacles, and the level it is on: first the ground, then the upper floors
    // of each building. Each building counts its floors from 1.
    let pages: Vec<(i32, &Drawing)> = [(0, marks)]
        .into_iter()
        .chain(
            buildings
                .iter()
                .flat_map(|building| (1..).zip(building.upper.iter().map(|storey| &storey.marks))),
        )
        .collect();
    let mut found = Vec::new();
    for &(level, page) in &pages {
        found.extend(read_marks(data, page, level)?);
    }
    // `flat` has the roofs to stand on, and `floors` everything above the ground, these roofs too.
    let flat: BTreeSet<Position> = above
        .iter()
        .filter(|tile| tile.terrain == ROOF)
        .map(|tile| tile.at)
        .collect();
    let walls: BTreeSet<Edge> = found.iter().filter_map(|(_, stand)| stand.edge()).collect();
    let floors: BTreeSet<Position> = above.iter().map(|tile| tile.at).collect();
    let parapets = parapets(&flat, &floors, &walls, &stairs)
        .into_iter()
        .map(|edge| (&data.parapet, Stand::Between(edge)));
    // The order here gives each obstacle its ID, and the rules go by IDs. Another order would give
    // other battles.
    let mut obstacles: Vec<ObstacleData> = (1..)
        .zip(found.into_iter().chain(parapets))
        .map(|(id, (kind, stand))| obstacle(id, kind, stand))
        .collect();

    let existing: BTreeSet<Position> = tiles.iter().map(|tile| tile.at).collect();
    let indoors = buildings
        .iter()
        .flat_map(places_indoors)
        .filter(|at| existing.contains(at))
        .collect();
    hang_doors(&mut obstacles, &indoors);

    let mut links = Vec::new();
    for &(level, page) in &pages {
        for (x, y) in tiles_marked(page, LADDER) {
            links.push(lean_ladder(Position { x, y, level }, &flat)?);
        }
    }
    links.extend(stairs);
    let used: BTreeSet<char> = tiles.iter().map(|tile| tile.terrain).collect();
    // The map format asks for this order (ADR0004). A `Position` by itself is sorted by X first.
    tiles.sort_by_key(|tile| (tile.at.level, tile.at.y, tile.at.x));
    Ok(MapData {
        name: name.clone(),
        width: ground.width(),
        height: ground.height(),
        terrain: data
            .terrain
            .iter()
            .filter(|kind| used.contains(&kind.letter))
            .cloned()
            .collect(),
        tiles,
        structures: structures(buildings, ground, &obstacles, &links),
        obstacles,
        links,
    })
}

/// List every tile that has this mark on it, row by row.
pub fn tiles_marked(marks: &Drawing, mark: char) -> impl Iterator<Item = Square> {
    marks.letters().filter_map(move |((column, row), letter)| {
        (is_odd(column) && is_odd(row) && letter == mark).then_some((column / 2, row / 2))
    })
}

/// The slope of a tile: the height of its low side, which way it goes up, as a number in
/// [`DIRECTIONS`], and how much higher its high side is. Level ground has a `rise` of 0.
#[derive(Clone, Copy)]
struct Surface {
    height: i32,
    up: usize,
    rise: i32,
}

impl Surface {
    const fn level(height: i32) -> Self {
        Self {
            height,
            up: 0,
            rise: 0,
        }
    }

    const fn tile(self, at: Position, terrain: char) -> Tile {
        let Self { height, up, rise } = self;
        Tile {
            at,
            terrain,
            height,
            up,
            rise,
        }
    }
}

fn ground_tiles(ground: &Drawing, relief: &Drawing) -> Result<Vec<Tile>, GeneratorError> {
    let mut tiles = Vec::new();
    for ((x, y), letter) in ground.letters() {
        let surface = match letter {
            NOTHING => continue,
            STAIRS => stair(ground, relief, (x, y))?,
            _ => surface(relief, (x, y))?,
        };
        tiles.push(surface.tile(Position { x, y, level: 0 }, letter));
    }
    Ok(tiles)
}

/// List the tiles of all upper floors and roofs of a building.
///
/// They are in the drawings of what is above each floor. A roof and the floor of the next storey
/// are the same thing there. What stairs on a floor look like is in the relief of that storey.
fn tiles_above(building: &Building) -> Result<Vec<Tile>, GeneratorError> {
    let mut tiles = Vec::new();
    for (level, letters) in roofs(building) {
        for ((x, y), letter) in letters.letters() {
            let surface = match letter {
                NOTHING | HOLE => continue,
                STAIRS => {
                    let storey = usize::try_from(level - 1)
                        .ok()
                        .and_then(|number| building.upper.get(number))
                        .ok_or_else(|| wrong((x, y), "stairs", "are on a roof"))?;
                    let Surface { height, up, rise } = stair(letters, &storey.relief, (x, y))?;
                    Surface {
                        height: STOREY * level + height,
                        up,
                        rise,
                    }
                }
                _ => Surface::level(STOREY * level),
            };
            tiles.push(surface.tile(Position { x, y, level }, letter));
        }
    }
    Ok(tiles)
}

/// List the drawings of what is above each floor, each with the level that this puts it on.
///
/// What is above the ground floor is on level 1, what is above the next floor on level 2.
fn roofs(building: &Building) -> impl Iterator<Item = (i32, &Drawing)> {
    let upper = building.upper.iter().map(|storey| &storey.roof);
    (1..).zip([&building.roof].into_iter().chain(upper))
}

fn wrong((x, y): Square, what: &str, why: &str) -> GeneratorError {
    GeneratorError::new(format!("The {what} at {x}, {y} {why}."))
}

fn height_of(letter: char) -> Option<i32> {
    match letter {
        LEVEL => Some(0),
        DITCH => Some(-LOW),
        '1'..='9' => i32::try_from(letter.to_digit(10)?).ok(),
        _ => None,
    }
}

/// Work out how high a tile is, and how it slopes.
///
/// An arrow does not say how steep it is. That depends on the level ground at both ends of its row
/// of arrows, which share the way up evenly. In `+>>88+`, two arrows go from 0 up to 8, so each
/// rises by 4. The first one starts at 0 and the second one at 4.
fn surface(relief: &Drawing, tile: Square) -> Result<Surface, GeneratorError> {
    let letter = relief.get(tile.0, tile.1);
    if let Some(height) = height_of(letter) {
        return Ok(Surface::level(height));
    }
    let (up, (dx, dy)) = direction(letter)
        .ok_or_else(|| wrong(tile, "ground", "has a height that means nothing"))?;
    let (behind, low) = end_of_slope(relief, tile, (-dx, -dy))?;
    let (ahead, high) = end_of_slope(relief, tile, (dx, dy))?;
    // `behind` and `ahead` say how many tiles away the level ground is. For the second arrow in
    // `+>>8` they are 2 and 1, and 2 + 1 - 1 = 2 arrows share the way up.
    let steps = behind + ahead - 1;
    let rise = (high - low) / steps;
    // Half of the rise has to be a whole number too, because people stand in the middle of a tile.
    if rise <= 0 || rise % 2 != 0 || rise * steps != high - low {
        let why = format!("cannot rise evenly from {low} to {high}");
        return Err(wrong(tile, "slope", &why));
    }
    Ok(Surface {
        height: low + rise * (behind - 1),
        up,
        rise,
    })
}

/// Return which way an arrow points, also as a number in [`DIRECTIONS`].
fn direction(arrow: char) -> Option<(usize, (i32, i32))> {
    let way = direction_of(arrow)?;
    let number = DIRECTIONS.into_iter().position(|other| other == way)?;
    Some((number, way))
}

/// Follow the same arrows one way until the ground is level. Return how many tiles away that is,
/// and the height there.
fn end_of_slope(
    relief: &Drawing,
    (x, y): Square,
    (dx, dy): (i32, i32),
) -> Result<(i32, i32), GeneratorError> {
    let arrow = relief.get(x, y);
    let mut steps = 1;
    loop {
        let letter = relief.get(x + dx * steps, y + dy * steps);
        if let Some(height) = height_of(letter) {
            return Ok((steps, height));
        }
        if letter != arrow {
            return Err(wrong(
                (x, y),
                "slope",
                "does not run between two level tiles",
            ));
        }
        steps += 1;
    }
}

/// Work out one of the two stairs in a row that climb a storey, counted from their floor.
///
/// The lower one goes from 0 to 4 and the upper one from 4 to 8, which is the next floor. This one
/// is the lower one if the tile ahead of it goes on with the same arrow, and the upper one if the
/// tile behind it does.
fn stair(letters: &Drawing, relief: &Drawing, tile: Square) -> Result<Surface, GeneratorError> {
    let (x, y) = tile;
    let arrow = relief.get(x, y);
    let (up, (dx, dy)) = direction(arrow).ok_or_else(|| wrong(tile, "stairs", "have no arrow"))?;
    let goes_on =
        |column, row| letters.get(column, row) == STAIRS && relief.get(column, row) == arrow;
    let half = STOREY / 2;
    let height = match (goes_on(x - dx, y - dy), goes_on(x + dx, y + dy)) {
        (false, true) => 0,
        (true, false) => half,
        _ => return Err(wrong(tile, "stairs", "are not two tiles long")),
    };
    Ok(Surface {
        height,
        up,
        rise: half,
    })
}

/// Link the upper stair of each pair to the floor that it leads to.
///
/// People get onto the lower stair and from there to the upper one by plain steps, because both are
/// on the same level. The floor ahead is on the next level, and only a link leads to another level.
#[expect(
    clippy::indexing_slicing,
    reason = "`direction` finds every `up` in this list"
)]
fn lead_stairs_up(data: &Game, tiles: &[Tile]) -> Result<Vec<Link>, GeneratorError> {
    let mut links = Vec::new();
    let find = |at: Position| tiles.iter().find(|tile| tile.at == at);
    for tile in tiles.iter().filter(|tile| tile.terrain == STAIRS) {
        let Position { x, y, level } = tile.at;
        let above = level + 1;
        if find(Position { x, y, level: above }).is_some() {
            return Err(wrong((x, y), "stairs", "have no hole above"));
        }
        // This is the lower stair. The upper one starts half a storey higher, and needs the link.
        if tile.height % STOREY == 0 {
            continue;
        }
        let (dx, dy) = DIRECTIONS[tile.up];
        let top = find(Position {
            x: x + dx,
            y: y + dy,
            level: above,
        })
        .filter(|top| {
            let is_passable = |letter| {
                let mut kinds = data.terrain.iter();
                kinds.any(|kind| kind.letter == letter && kind.passable)
            };
            top.rise == 0 && is_passable(top.terrain)
        })
        .ok_or_else(|| wrong((x, y), "stairs", "lead nowhere"))?;
        links.push(Link {
            a: tile.at,
            b: top.at,
            kind: "stairs".to_owned(),
            cost: STAIRS_COST,
        });
    }
    Ok(links)
}

/// Lean a ladder against the building beside its foot, up to the lowest flat roof there that is
/// higher than its foot.
///
/// When there are roofs on several sides, the first one in the order of [`DIRECTIONS`] counts.
fn lean_ladder(foot: Position, roof: &BTreeSet<Position>) -> Result<Link, GeneratorError> {
    let top = DIRECTIONS
        .into_iter()
        .find_map(|(dx, dy)| {
            // The set is sorted by X, then Y, then level, so all roofs above one spot are next to
            // each other. This range has just those from the next level up, and the first is the
            // lowest.
            let from = Position {
                level: foot.level + 1,
                ..foot.beside(dx, dy)
            };
            let highest = Position {
                level: i32::MAX,
                ..from
            };
            roof.range(from..=highest).next()
        })
        .ok_or_else(|| wrong((foot.x, foot.y), "ladder", "has no roof beside it"))?;
    let cost = u32::try_from(LADDER_COST * (top.level - foot.level))
        .map_err(|error| GeneratorError::new(error.to_string()))?;
    Ok(Link {
        a: foot,
        b: *top,
        kind: "ladder".to_owned(),
        cost,
    })
}

impl Stand {
    const fn edge(&self) -> Option<Edge> {
        match self {
            Self::On(_) => None,
            Self::Between(edge) => Some(*edge),
        }
    }
}

fn obstacle(id: u32, kind: &Kind, stand: Stand) -> ObstacleData {
    let edge = stand.edge();
    ObstacleData {
        id,
        kind: kind.name.clone(),
        height: kind.height,
        crossable: kind.crossable,
        cover: kind.cover,
        hp: kind.hp,
        toughness: kind.toughness,
        glass: kind.glass,
        starts_open: kind.starts_open,
        swings_into: None,
        tiles: match stand {
            Stand::On(tiles) => tiles,
            Stand::Between(_) => Vec::new(),
        },
        edge,
    }
}

/// List what a drawing has on tiles and edges, in reading order.
///
/// Odd and even places mean different things in a drawing with edges, which has 2W + 1 columns:
///
/// - Odd column and odd row: a tile, and what stands on it, such as a crate.
/// - Odd column and even row: the north edge of a tile, with a wall or a joint.
/// - Even column and odd row: the west edge of a tile, with a wall or a joint.
/// - Even column and even row: a corner, where four tiles meet. Nothing stands there.
///
/// Half of the column, rounded down, is the X of the tile. So columns 6 and 7 are the west edge and
/// the middle of tile 3. A thing on several tiles comes up once, at its first tile. `joined` has
/// all of its tiles, so that the others are skipped.
fn read_marks<'data>(
    data: &'data Game,
    marks: &Drawing,
    level: i32,
) -> Result<Vec<(&'data Kind, Stand)>, GeneratorError> {
    let mut found = Vec::new();
    let mut joined = BTreeSet::new();
    for ((column, row), mark) in marks.letters() {
        let (x, y) = (column / 2, row / 2);
        let axis = match (is_odd(column), is_odd(row)) {
            (false, false) => continue,
            (true, true) => {
                if let Some(kind) = data.blocks.get(&mark)
                    && !joined.contains(&(x, y))
                {
                    let tiles = joined_to(marks, (x, y));
                    joined.extend(tiles.iter().map(|&(_, square)| square));
                    let on = tiles.iter().map(|&(_, square)| on_level(square, level));
                    found.push((kind, Stand::On(on.collect())));
                }
                continue;
            }
            (true, false) => NORTH_EDGE,
            (false, true) => WEST_EDGE,
        };
        if mark == JOINT {
            check_joint(data, marks, (column, row))?;
        } else if let Some(kind) = data.walls.get(&mark) {
            found.push((kind, Stand::Between(Edge { x, y, level, axis })));
        } else {
            // Nothing is there.
        }
    }
    Ok(found)
}

fn check_joint(data: &Game, marks: &Drawing, (column, row): Square) -> Result<(), GeneratorError> {
    // An edge in an odd row is between two tiles side by side, so look one column left and right.
    // One in an odd column is between two tiles above each other, so look one row up and down.
    let (across, down) = (i32::from(is_odd(row)), i32::from(is_odd(column)));
    let before = marks.get(column - across, row - down);
    let after = marks.get(column + across, row + down);
    if before == after && data.blocks.contains_key(&before) {
        Ok(())
    } else {
        Err(GeneratorError::new(format!(
            "The joint in column {column} of row {row} does not join one thing."
        )))
    }
}

const fn on_level((x, y): Square, level: i32) -> Position {
    Position { x, y, level }
}

/// Return a tile and every tile that joints connect it to.
///
/// This is a [flood fill]: go from the first tile over every joint to the next one, until there is
/// nothing new. Each tile is in the set as (Y, (X, Y)). The set is sorted by the first number
/// first, which gives reading order. (X, Y) alone would go column by column.
///
/// [flood fill]: https://en.wikipedia.org/wiki/Flood_fill
fn joined_to(marks: &Drawing, first: Square) -> BTreeSet<(i32, Square)> {
    let mut found = BTreeSet::from([(first.1, first)]);
    let mut queue = vec![first];
    while let Some((x, y)) = queue.pop() {
        for (dx, dy) in DIRECTIONS {
            let beside = (x + dx, y + dy);
            let edge = marks.get(2 * x + 1 + dx, 2 * y + 1 + dy);
            if edge == JOINT && found.insert((beside.1, beside)) {
                queue.push(beside);
            }
        }
    }
    found
}

/// Put a low wall on every side of a flat roof where people could fall off: where there is no floor
/// beside it, no wall yet, and no stairs that come up.
///
/// The roofs are in the order of their positions, and the sides of each in that of [`DIRECTIONS`].
fn parapets(
    roof: &BTreeSet<Position>,
    floors: &BTreeSet<Position>,
    walls: &BTreeSet<Edge>,
    stairs: &[Link],
) -> Vec<Edge> {
    let mut edges = Vec::new();
    for &tile in roof {
        for (dx, dy) in DIRECTIONS {
            let beside = tile.beside(dx, dy);
            let edge = Edge::beside(tile, dx, dy);
            let is_way_up = stairs
                .iter()
                .any(|link| link.b == tile && (link.a.x, link.a.y) == (beside.x, beside.y));
            if !floors.contains(&beside) && !walls.contains(&edge) && !is_way_up {
                edges.push(edge);
            }
        }
    }
    edges
}

/// Let every door swing into the smaller of the two rooms it is between, as ADR0004 says.
///
/// When both sides are equally large, a door swings to the south or east. `min_by_key` takes the
/// first of several smallest ones, and [`tiles_at`] lists that side first.
fn hang_doors(obstacles: &mut [ObstacleData], indoors: &BTreeSet<Position>) {
    let walls: BTreeSet<Edge> = obstacles.iter().filter_map(|each| each.edge).collect();
    for door in obstacles
        .iter_mut()
        .filter(|each| each.starts_open.is_some())
    {
        door.swings_into = tiles_at(door)
            .into_iter()
            .min_by_key(|&tile| room_size(tile, &walls, indoors));
    }
}

/// Count the tiles that somebody under a roof can get to without crossing an edge that has anything
/// on it, even a door or a railing.
///
/// This is a flood fill, as in [`joined_to`]. Outdoors, return more than any room can have.
fn room_size(tile: Position, walls: &BTreeSet<Edge>, indoors: &BTreeSet<Position>) -> usize {
    if !indoors.contains(&tile) {
        return indoors.len() + 1;
    }
    let mut found = BTreeSet::from([tile]);
    let mut queue = vec![tile];
    while let Some(here) = queue.pop() {
        for (dx, dy) in DIRECTIONS {
            let beside = here.beside(dx, dy);
            let is_open = indoors.contains(&beside) && !walls.contains(&Edge::beside(here, dx, dy));
            if is_open && found.insert(beside) {
                queue.push(beside);
            }
        }
    }
    found.len()
}

/// Return the tiles an obstacle stands on, or the two beside its edge: first the one to the south
/// or east.
///
/// An edge has the X and Y of the tile that it is the north or west side of, so that tile is to the
/// south or east of it.
fn tiles_at(obstacle: &ObstacleData) -> Vec<Position> {
    obstacle.edge.map_or_else(
        || obstacle.tiles.clone(),
        |Edge { x, y, level, axis }| {
            let tile = Position { x, y, level };
            let before = if axis == WEST_EDGE {
                tile.beside(-1, 0)
            } else {
                tile.beside(0, -1)
            };
            vec![tile, before]
        },
    )
}

/// List every place under the roof of a building, even where a floor has a hole.
///
/// What is above a floor is one level higher than the people under it, hence the `above - 1`.
fn places_indoors(building: &Building) -> Vec<Position> {
    roofs(building)
        .flat_map(|(above, letters)| {
            letters
                .letters()
                .filter(|&(_, letter)| letter != NOTHING)
                .map(move |((x, y), _)| Position {
                    x,
                    y,
                    level: above - 1,
                })
        })
        .collect()
}

/// Work out what belongs to each building.
///
/// `left` has the obstacles that no building has taken yet. So a wall that two of them share goes
/// to the first.
fn structures(
    buildings: &[Building],
    ground: &Drawing,
    obstacles: &[ObstacleData],
    links: &[Link],
) -> Vec<Structure> {
    let mut left: Vec<&ObstacleData> = obstacles.iter().collect();
    buildings
        .iter()
        .map(|building| {
            let (inside, upstairs): (Vec<Position>, Vec<Position>) = places_indoors(building)
                .into_iter()
                .partition(|at| at.level == 0);
            let floors = inside
                .into_iter()
                .filter(|at| ground.get(at.x, at.y) != NOTHING);
            let above = roofs(building).flat_map(|(level, letters)| {
                letters
                    .letters()
                    .filter(|&(_, letter)| letter != NOTHING && letter != HOLE)
                    .map(move |((x, y), _)| Position { x, y, level })
            });
            let tiles: Vec<Position> = floors.chain(above).collect();
            // `upstairs` adds the holes in the floors, so that a railing beside one belongs to the
            // building.
            let own: BTreeSet<Position> = tiles.iter().copied().chain(upstairs).collect();
            let (parts, others): (Vec<_>, Vec<_>) = left
                .iter()
                .partition(|each| tiles_at(each).iter().any(|at| own.contains(at)));
            left = others;
            let supports: Vec<u32> = parts
                .iter()
                .filter(|part| is_support(part))
                .map(|part| part.id)
                .collect();
            Structure {
                name: building.name.clone(),
                tiles,
                obstacles: parts.iter().map(|part| part.id).collect(),
                links: links
                    .iter()
                    .enumerate()
                    .filter_map(|(number, link)| own.contains(&link.b).then_some(number))
                    .collect(),
                // Half of the supports, rounded up. With 0, the building never collapses.
                needs: if supports.len() >= FEWEST_SUPPORTS {
                    supports.len().div_ceil(2)
                } else {
                    0
                },
                supports,
            }
        })
        .collect()
}

/// Say whether an obstacle carries the building. The rule is in
/// `docs/rules.md#buildings-that-collapse`.
///
/// A low wall counts and a low thing on a tile does not, so a window does and a stone altar does
/// not.
fn is_support(obstacle: &ObstacleData) -> bool {
    let lowest = if obstacle.edge.is_none() { HIGH } else { LOW };
    obstacle.starts_open.is_none()
        && obstacle.toughness == EXPLOSIONS
        && obstacle.height >= lowest
        && tiles_at(obstacle).iter().all(|at| at.level == 0)
}
